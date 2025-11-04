# thyroidapp/ml_loader.py
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Dict, Any

import joblib
from django.conf import settings

from typing import List

def get_feature_list() -> List[str]:
    data = load_schema_only()
    return data["features"]

def _models_dir() -> Path:
    media_root = getattr(settings, "MEDIA_ROOT", None)
    base = Path(media_root) if media_root else (Path(settings.BASE_DIR) / "media")
    models = base / "models"
    models.mkdir(parents=True, exist_ok=True)
    return models


def _resolve_schema_path(models_dir: Path) -> Path:
    # 기본: schema.json, 폴백: feature_schema.json
    schema = models_dir / "schema.json"
    if schema.exists():
        return schema
    legacy = models_dir / "feature_schema.json"
    if legacy.exists():
        return legacy
    raise FileNotFoundError(
        f"Schema not found in {models_dir} (expected 'schema.json' or 'feature_schema.json')"
    )


@lru_cache(maxsize=1)
def load_schema_only() -> Dict[str, Any]:
    """
    무거운 파이프라인은 로드하지 않고 스키마(JSON)만 읽어 반환.
    UI에서 /api/schema 호출 시 이 경량 함수를 사용하면 빠릅니다.
    """
    models_dir = _models_dir()
    schema_path = _resolve_schema_path(models_dir)

    with schema_path.open("r", encoding="utf-8") as f:
        schema = json.load(f)

    features = schema.get("features") or []
    if not isinstance(features, list) or not features:
        raise ValueError(
            "Invalid schema: 'features' must be a non-empty list. "
            f"Schema file: {schema_path}"
        )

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
    """
    (기존 함수) 파이프라인과 스키마를 함께 로드. 예측(/api/predict)에서만 사용하세요.
    """
    models_dir = _models_dir()

    pipe_path = models_dir / "thyroid_pipeline.joblib"
    if not pipe_path.exists():
        raise FileNotFoundError(f"Model not found: {pipe_path}")

    schema_path = _resolve_schema_path(models_dir)

    pipeline = joblib.load(pipe_path)
    with schema_path.open("r", encoding="utf-8") as f:
        schema = json.load(f)

    features = schema.get("features") or []
    if not isinstance(features, list) or not features:
        raise ValueError(
            "Invalid schema: 'features' must be a non-empty list. "
            f"Schema file: {schema_path}"
        )

    target = schema.get("target") or schema.get("target_name") or "is_abnormal"
    version = schema.get("version", "v1")

    return {
        "pipeline": pipeline,
        "schema": schema,
        "features": features,
        "target": target,
        "version": version,
        "paths": {"model": str(pipe_path), "schema": str(schema_path)},
    }


def clear_artifacts_cache() -> None:
    load_artifacts.cache_clear()


def clear_schema_cache() -> None:
    load_schema_only.cache_clear()
