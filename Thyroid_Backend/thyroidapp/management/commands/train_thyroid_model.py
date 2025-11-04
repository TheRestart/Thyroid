# thyroidapp/management/commands/train_thyroid_model.py
from __future__ import annotations

import json
from pathlib import Path
from typing import List

import numpy as np
import pandas as pd
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from joblib import dump
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    auc,
    classification_report,
    confusion_matrix,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from thyroidapp.models import ThyroidRecord


class Command(BaseCommand):
    help = (
        "DB의 thyroid_record를 읽어 SVM(RBF) 모델을 학습하고, "
        "아티팩트(모델=thyroid_pipeline.joblib, 스키마=schema.json, "
        "지표=metrics.json, ROC=auc.png)를 MEDIA_ROOT/models에 덮어써서 저장합니다. "
        "사용 피처는 TSH, T3, TT4, T4U, FTI 5개만 사용합니다."
    )

    # ------------------------------ 옵션 ------------------------------
    def add_arguments(self, parser):
        parser.add_argument("--test-size", type=float, default=0.2, help="train/test 분할 비율 (기본 0.2)")
        parser.add_argument("--seed", type=int, default=42, help="random_state (기본 42)")
        parser.add_argument("--downsample", action="store_true", help="정상 클래스를 비정상 수에 맞춰 다운샘플링")
        parser.add_argument("--n-jobs", type=int, default=1, help="GridSearchCV 병렬 작업 수 (Windows 권장: 1)")

    # ------------------------------ 유틸 ------------------------------
    @staticmethod
    def _ensure_models_dir() -> Path:
        base = Path(getattr(settings, "MEDIA_ROOT", Path(settings.BASE_DIR) / "media"))
        models_dir = base / "models"
        models_dir.mkdir(parents=True, exist_ok=True)
        return models_dir

    @staticmethod
    def _to_float(v) -> float | None:
        if v is None:
            return None
        if isinstance(v, (int, float)):
            return float(v)
        s = str(v).strip()
        if s in ("?", "", "nan", "None", "NaN"):
            return None
        try:
            return float(s)
        except Exception:
            return None

    @staticmethod
    def _label_y(diagnosis: str) -> int:
        # names 파일 기준: '-' 만 정상(0), 나머지 진단 문자열은 비정상(1)
        return 0 if str(diagnosis).strip() == "-" else 1

    # ------------------------------ 본체 ------------------------------
    def handle(self, *args, **opts):
        test_size: float = opts["test_size"]
        seed: int = opts["seed"]
        do_downsample: bool = opts["downsample"]
        n_jobs: int = opts["n_jobs"]

        # 1) DB → DataFrame (필요 컬럼만)
        qs = ThyroidRecord.objects.all().values(
            "record_id", "diagnosis", "tsh", "t3", "tt4", "t4u", "fti"
        )
        df = pd.DataFrame(list(qs))
        if df.empty:
            raise CommandError("DB에 데이터가 없습니다. 먼저 init_thyroid로 적재해 주세요.")

        # 타깃 생성 (정상0 / 비정상1)
        df["target"] = df["diagnosis"].apply(self._label_y)

        # 피처(문헌에서 많이 쓰이는 5개)
        feature_cols: List[str] = ["tsh", "t3", "tt4", "t4u", "fti"]

        # 숫자 변환
        for c in feature_cols:
            df[c] = df[c].apply(self._to_float)

        X = df[feature_cols].copy()
        y = df["target"].astype(int).values

        self.stdout.write(
            f"🔹 DB → DataFrame: X={X.shape}, y={y.shape}  "
            f"(비정상={int(y.sum())}, 정상={int((y==0).sum())})"
        )

        # 2) (옵션) 정상 다운샘플링
        if do_downsample:
            rng = np.random.RandomState(seed)
            idx_abn = np.where(y == 1)[0]
            idx_norm = np.where(y == 0)[0]
            n_abn = len(idx_abn)
            if n_abn == 0 or len(idx_norm) == 0:
                raise CommandError("클래스 분포가 치우쳐 다운샘플링 불가.")
            choose_norm = rng.choice(idx_norm, size=n_abn, replace=False)
            keep_idx = np.concatenate([idx_abn, choose_norm])
            X = X.iloc[keep_idx].reset_index(drop=True)
            y = y[keep_idx]
            self.stdout.write(f"🔹 다운샘플링 후 분포: 정상={(y==0).sum()}, 비정상={(y==1).sum()}")

        # 3) Train / Test split (전처리 전에 분리)
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=test_size, random_state=seed, stratify=y
        )

        # 4) Pipeline (전처리+모델)
        numeric_transformer = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]
        )
        preprocessor = ColumnTransformer(
            transformers=[("num", numeric_transformer, feature_cols)],
            remainder="drop",
        )
        clf = SVC(kernel="rbf", probability=True, random_state=seed)
        pipe = Pipeline(steps=[("prep", preprocessor), ("clf", clf)])

        # 5) GridSearchCV (Windows 안전: n_jobs=1 기본)
        cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
        param_grid = {
            "clf__C": [0.3, 1, 3, 10],
            "clf__gamma": ["scale", 0.03, 0.01],
            "clf__class_weight": [None, "balanced"],
        }
        gs = GridSearchCV(
            estimator=pipe,
            param_grid=param_grid,
            scoring="roc_auc",
            cv=cv,
            n_jobs=n_jobs,
            refit=True,
            verbose=1,
        )
        gs.fit(X_train, y_train)
        best_pipe: Pipeline = gs.best_estimator_

        # 6) 평가
        y_pred = best_pipe.predict(X_test)
        y_proba = best_pipe.predict_proba(X_test)[:, 1]
        auc_val = roc_auc_score(y_test, y_proba)
        fpr, tpr, _ = roc_curve(y_test, y_proba)
        auc_curve_val = auc(fpr, tpr)
        cm = confusion_matrix(y_test, y_pred)
        report = classification_report(y_test, y_pred, output_dict=True)

        self.stdout.write(f"✅ Best params: {gs.best_params_}")
        self.stdout.write(f"✅ ROC-AUC: {auc_val:.4f} (curve AUC={auc_curve_val:.4f})")

        # 7) 결과/모델 고정 파일명으로 저장 (항상 덮어쓰기)
        models_dir = self._ensure_models_dir()
        PIPE_PATH = models_dir / "thyroid_pipeline.joblib"
        SCHEMA_PATH = models_dir / "schema.json"
        METRICS_PATH = models_dir / "metrics.json"
        ROC_PATH = models_dir / "auc.png"

        # (1) 모델 저장
        dump(best_pipe, PIPE_PATH)

        # (2) 스키마(JSON) - 피처 순서/타깃 매핑/전처리 요약/모델 파라미터
        schema = {
            "feature_order": feature_cols,                # 예측 입력 순서 (API에서 재배열용)
            "target_labels": ["normal", "abnormal"],      # 0, 1 순
            "preprocessing": {"imputer": "median", "scaler": "standard"},
            "model": {"type": "svm_rbf", "best_params": gs.best_params_, "cv_scoring": "roc_auc"},
        }
        with open(SCHEMA_PATH, "w", encoding="utf-8") as f:
            json.dump(schema, f, ensure_ascii=False, indent=2)

        # (3) 메트릭(JSON)
        metrics = {
            "best_params": gs.best_params_,
            "cv_best_score": float(gs.best_score_),
            "test": {
                "accuracy": float(report["accuracy"]),
                "precision": float(report["1"]["precision"]),
                "recall": float(report["1"]["recall"]),
                "f1": float(report["1"]["f1-score"]),
                "roc_auc": float(auc_val),
                "confusion_matrix": cm.tolist(),
            },
            "n_train": int(len(X_train)),
            "n_test": int(len(X_test)),
            "downsampled": bool(do_downsample),
        }
        with open(METRICS_PATH, "w", encoding="utf-8") as f:
            json.dump(metrics, f, ensure_ascii=False, indent=2)

        # (4) ROC 곡선 저장 (백엔드 서버/Windows에서 GUI 없이 저장)
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt

            plt.figure()
            plt.plot(fpr, tpr, label=f"AUC={auc_val:.3f}")
            plt.plot([0, 1], [0, 1], linestyle="--")
            plt.xlabel("False Positive Rate")
            plt.ylabel("True Positive Rate")
            plt.title("ROC Curve (SVM-RBF)")
            plt.legend(loc="lower right")
            plt.tight_layout()
            plt.savefig(ROC_PATH, dpi=150)
            plt.close()
        except Exception as e:
            self.stdout.write(self.style.WARNING(f"[WARN] ROC 저장 중 예외: {e} (무시하고 진행)"))

        # 8) 콘솔 안내
        self.stdout.write("")
        self.stdout.write("=== Saved Artifacts (override) ===")
        self.stdout.write(f"Model  : {PIPE_PATH}")
        self.stdout.write(f"Schema : {SCHEMA_PATH}")
        self.stdout.write(f"Metrics: {METRICS_PATH}")
        self.stdout.write(f"ROC    : {ROC_PATH}")
        self.stdout.write("완료. API(/api/schema, /api/predict)에서 이 아티팩트를 그대로 사용합니다.")
