from __future__ import annotations
import os, json
from pathlib import Path
from functools import lru_cache
from typing import Dict, Any, List, Optional

import numpy as np
import pandas as pd
import joblib

from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

BASE_DIR = Path(__file__).resolve().parent
MODELS_DIR = BASE_DIR / "models"


# API Key Gate
API_KEY = os.getenv("ML_SERVICE_API_KEY", "")


@app.before_request
def check_api_key():
    if request.path in ("/health",):
        return
    if API_KEY:
        if request.headers.get("X-API-Key") != API_KEY:
            return jsonify({"detail": "Unauthorized"}), 401

# Loaders
def _resolve_schema_path(models_dir: Path) -> Path:
    schema = models_dir / "schema.json"
    if schema.exists():
        return schema
    legacy = models_dir / "feature_schema.json"
    if legacy.exists():
        return legacy
    raise FileNotFoundError("schema.json 또는 feature_schema.json 이 models/ 폴더에 필요합니다.")

@lru_cache(maxsize=1)
def load_schema_only() -> Dict[str, Any]:
    schema_path = _resolve_schema_path(MODELS_DIR)
    with schema_path.open("r", encoding="utf-8") as f:
        schema = json.load(f)

    features = schema.get("features") or []
    if not isinstance(features, list) or not features:
        raise ValueError("Invalid schema: 'features' must be a non-empty list")

    target = schema.get("target") or schema.get("target_name") or "is_abnormal"
    version = schema.get("version", "v1")
    return {
        "schema": schema,
        "features": features,
        "target": target,
        "version": version,
        "paths": {"schema": str(schema_path)},
    }

@lru_cache(maxsize=1)
def load_artifacts() -> Dict[str, Any]:
    pipe_path = MODELS_DIR / "thyroid_pipeline.joblib"
    if not pipe_path.exists():
        raise FileNotFoundError(f"Model not found: {pipe_path}")
    pipeline = joblib.load(pipe_path)
    schema = load_schema_only()
    return {
        "pipeline": pipeline,
        "features": schema["features"],
        "target": schema["target"],
        "version": schema["version"],
    }

# 데이터셋 로더 (CSV/Parquet 지원)
@lru_cache(maxsize=1)
def load_dataset() -> pd.DataFrame:
    """
    models/ 아래의 데이터 파일을 로드합니다.
      - 우선순위: dataset.parquet -> dataset.csv -> records.csv
      - 스키마(features) 컬럼만 선택
    """
    schema = load_schema_only()
    feats: List[str] = schema["features"]

    candidates = [
        MODELS_DIR / "dataset.parquet",
        MODELS_DIR / "dataset.csv",
        MODELS_DIR / "records.csv",
    ]
    path: Optional[Path] = next((p for p in candidates if p.exists()), None)
    if not path:
        raise FileNotFoundError(
            f"Dataset not found. Put one of "
            f"{[str(p) for p in candidates]} under models/."
        )

    if path.suffix.lower() == ".parquet":
        df = pd.read_parquet(path)
    else:
        # CSV 는 기본 utf-8로 시도 후, 실패 시 cp949 등도 시도
        try:
            df = pd.read_csv(path)
        except UnicodeDecodeError:
            df = pd.read_csv(path, encoding="cp949")

    # 스키마에 정의된 feature만 유지
    missing = [f for f in feats if f not in df.columns]
    if missing:
        raise ValueError(f"Dataset missing feature columns: {missing}")

    df = df[feats].copy()
    return df

# Helpers
def _is_minimal(req) -> bool:
    qp = req.args.get("minimal")
    if qp is not None:
        return qp in ("1", "true", "True", "t", "yes", "y")
    try:
        body_min = (req.get_json(silent=True) or {}).get("minimal")
        return str(body_min).lower() in ("1", "true", "t", "yes", "y")
    except Exception:
        return False

def _get_int(value, default: int) -> int:
    try:
        return int(value)
    except Exception:
        return default



# Routes
@app.route("/health", methods=["GET"])
def health():
    try:
        _ = load_schema_only()
        return jsonify({"status": "ok"}), 200
    except Exception as e:
        return jsonify({"status": "error", "detail": str(e)}), 500

@app.route("/schema", methods=["GET"])
def schema_view():
    try:
        data = load_schema_only()
        if _is_minimal(request):
            return jsonify(data["features"]), 200
        return jsonify({
            "version": data["version"],
            "features": data["features"],
            "target": data["target"],
            "raw_schema": data["schema"],
        }), 200
    except FileNotFoundError as e:
        return jsonify({"detail": str(e)}), 404
    except Exception as e:
        return jsonify({"detail": str(e)}), 500

@app.route("/data", methods=["POST", "GET"])
def data_view():
    """
    데이터 페이징/샘플 API
    - 요청:
        GET/POST 모두 지원
        쿼리/바디:
          start: 시작 인덱스(0-base). 미지정 시 샘플링 모드
          count: 개수 (기본 50)
          sample: 1/true → start 무시하고 무작위 샘플(n=count)
    - 응답:
      {
        "features": [...],
        "rows": [{f1:..., f2:...}, ...],
        "row_count": N,          // 이번 응답 행수
        "total": TOTAL_ROWS,     // 전체 행수
        "start": S,              // 시작 인덱스(샘플 모드는 None)
        "count": C               // 요청 count
      }
    """
    try:
        schema = load_schema_only()
        feats: List[str] = schema["features"]
        df = load_dataset()
    except FileNotFoundError as e:
        return jsonify({"detail": str(e)}), 404
    except Exception as e:
        return jsonify({"detail": f"dataset load error: {e}"}), 500

    payload = (request.get_json(silent=True) or {}) if request.method == "POST" else {}
    # 우선순위: 쿼리스트링 > 바디
    start_raw = request.args.get("start", payload.get("start"))
    count_raw = request.args.get("count", payload.get("count", 50))
    sample_raw = request.args.get("sample", payload.get("sample", 0))

    count = _get_int(count_raw, 50)
    sample_mode = str(sample_raw).lower() in ("1", "true", "t", "yes", "y")

    total = int(len(df))
    rows_df: pd.DataFrame

    if sample_mode or start_raw is None:
        # 샘플링 모드 (기존 count-only 동작과 동일)
        if total == 0:
            return jsonify({"detail": "no data"}), 404
        n = min(max(count, 0), total)
        rows_df = df.sample(n=n, random_state=42) if n < total else df.copy()
        start = None
    else:
        # 페이징 모드 (start + count)
        start = _get_int(start_raw, 0)
        if start < 0: start = 0
        end = min(start + max(count, 0), total)
        if start >= total:
            return jsonify({"detail": "start out of range", "total": total}), 416
        rows_df = df.iloc[start:end].copy()

    return jsonify({
        "features": feats,
        "rows": rows_df.to_dict(orient="records"),
        "row_count": int(len(rows_df)),
        "total": total,
        "start": start,
        "count": count,
    }), 200

@app.route("/predict", methods=["POST"])
def predict():
    try:
        art = load_artifacts()
        feats: List[str] = art["features"]
        pipe = art["pipeline"]

        payload = request.get_json(force=True, silent=False) or {}
        minimal = _is_minimal(request)

        # ---- 입력 → DataFrame 정규화 ----
        X_df = None

        if "rows" in payload:
            rows = payload["rows"]
            if not isinstance(rows, list) or not rows:
                return jsonify({"detail": "rows must be a non-empty list"}), 400
            tmp = pd.DataFrame(rows)
            for f in feats:
                if f not in tmp.columns:
                    tmp[f] = np.nan
            X_df = tmp[feats].copy()

        elif "matrix" in payload:
            mat = payload["matrix"]
            if not isinstance(mat, list) or len(mat) == 0:
                return jsonify({"detail": "matrix must be a non-empty list"}), 400
            order = payload.get("order")
            if order:
                if sorted(order) != sorted(feats) or len(order) != len(feats):
                    return jsonify({"detail": "order must contain same feature names as schema"}), 400
                idx = [order.index(f) for f in feats]
                mat = [[row[i] for i in idx] for row in mat]
            X_df = pd.DataFrame(mat, columns=feats)

        elif "values" in payload:
            vals = payload["values"]
            order = payload.get("order")
            if not isinstance(vals, (list, tuple)):
                return jsonify({"detail": "values must be list"}), 400
            if order:
                if sorted(order) != sorted(feats) or len(order) != len(feats):
                    return jsonify({"detail": "order must contain same feature names as schema"}), 400
                idx = [order.index(f) for f in feats]
                vals = [vals[i] for i in idx]
            elif len(vals) != len(feats):
                return jsonify({"detail": f"values must have length {len(feats)} or provide 'order'"}), 400
            X_df = pd.DataFrame([vals], columns=feats)

        else:
            return jsonify({"detail": "Provide rows/matrix/values"}), 400

        for f in feats:
            X_df[f] = pd.to_numeric(X_df[f], errors="coerce")

        pred = pipe.predict(X_df).tolist()
        if minimal:
            return jsonify({"pred": pred}), 200

        proba = pipe.predict_proba(X_df)[:, 1].tolist() if hasattr(pipe, "predict_proba") else None
        return jsonify({
            "features": feats,
            "pred": pred,
            "proba": proba,
            "count": len(pred),
            "model_version": art["version"],
        }), 200

    except FileNotFoundError as e:
        return jsonify({"detail": str(e)}), 404
    except Exception as e:
        return jsonify({"detail": f"prediction failed: {e}"}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "9000")), debug=True)
