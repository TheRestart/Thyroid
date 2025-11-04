# thyroidapp/api_views.py
from typing import List, Dict, Any, Optional, Tuple
import time
import numpy as np
import pandas as pd
import requests

from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticatedOrReadOnly

from .models import ThyroidRecord

# 환자/예측 모델 (저장용)
try:
    from patients.models import Patient, Prediction
except Exception:
    Patient = None
    Prediction = None


# Helpers: ML service access
def _ml_url(path: str) -> str:
    base = getattr(settings, "ML_SERVICE_URL", "http://127.0.0.1:9000")
    return f"{base.rstrip('/')}{path}"

def _ml_headers() -> Dict[str, str]:
    api_key = getattr(settings, "ML_SERVICE_API_KEY", "")
    hdr = {"Content-Type": "application/json"}
    if api_key:
        hdr["X-API-Key"] = api_key
    return hdr

def _is_minimal(request) -> bool:
    qp = request.query_params.get("minimal")
    if qp is not None:
        return qp in ("1", "true", "True", "t", "yes", "y")
    try:
        body_min = request.data.get("minimal")
        return str(body_min).lower() in ("1", "true", "t", "yes", "y")
    except Exception:
        return False


# Schema cache (optional)
_schema_cache_full: Optional[Tuple[float, Dict[str, Any]]] = None   # (ts, full_schema_json)
_schema_cache_min: Optional[Tuple[float, List[str]]] = None         # (ts, features_only)

def _schema_ttl() -> int:
    return int(getattr(settings, "ML_SCHEMA_TTL_SECONDS", 300))

def _get_schema_from_ml(minimal: bool, timeout: int) -> Any:
    r = requests.get(
        _ml_url("/schema"),
        params={"minimal": "1" if minimal else "0"},
        headers=_ml_headers(),
        timeout=timeout,
    )
    r.raise_for_status()
    return r.json()

def _get_schema(minimal: bool) -> Any:
    ttl = _schema_ttl()
    now = time.time()
    timeout = getattr(settings, "ML_SERVICE_TIMEOUT", 10)
    global _schema_cache_full, _schema_cache_min

    if minimal:
        if _schema_cache_min and (now - _schema_cache_min[0] < ttl):
            return _schema_cache_min[1]
        data = _get_schema_from_ml(minimal=True, timeout=timeout)
        _schema_cache_min = (now, data)
        return data
    else:
        if _schema_cache_full and (now - _schema_cache_full[0] < ttl):
            return _schema_cache_full[1]
        data = _get_schema_from_ml(minimal=False, timeout=timeout)
        _schema_cache_full = (now, data)
        return data


def _df_nonnull(qs, cols: List[str]):
    for c in cols:
        qs = qs.exclude(**{f"{c}__isnull": True})
    return qs


# Views
class SchemaView(APIView):
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get(self, request):
        minimal = _is_minimal(request)
        try:
            data = _get_schema(minimal=minimal)
            return Response(data, status=200)
        except requests.HTTPError as e:
            try:
                err = e.response.json()
            except Exception:
                err = {"detail": str(e)}
            return Response(err, status=e.response.status_code)
        except requests.Timeout:
            return Response({"detail": "ML service timeout"}, status=504)
        except requests.ConnectionError:
            return Response({"detail": "ML service unreachable"}, status=503)
        except Exception as e:
            return Response({"detail": f"schema fetch error: {e}"}, status=502)


class DataRequestView(APIView):
    """
    POST /api/data
    Body 예시:
      { "count": 50 }                       # 샘플링 (기본)
      { "start": 100, "count": 50 }         # 페이징
      { "count": 50, "sample": 1 }          # 명시적 샘플링

    동작: ML 서비스 /data 로 프록시
    응답: { features, rows, row_count, total, start, count }
    """
    permission_classes = [IsAuthenticatedOrReadOnly]

    def post(self, request):
        timeout = getattr(settings, "ML_SERVICE_TIMEOUT", 10)

        # 전달 파라미터 구성 (필요한 키만 전달)
        payload: Dict[str, Any] = {}
        if "start" in request.data:
            payload["start"] = request.data.get("start")
        if "count" in request.data:
            payload["count"] = request.data.get("count")
        if "sample" in request.data:
            payload["sample"] = request.data.get("sample")

        try:
            r = requests.post(
                _ml_url("/data"),
                json=payload or {"count": 50},
                headers=_ml_headers(),
                timeout=timeout,
            )
        except requests.Timeout:
            return Response({"detail": "ML service timeout"}, status=504)
        except requests.ConnectionError:
            return Response({"detail": "ML service unreachable"}, status=503)
        except Exception as e:
            return Response({"detail": f"ML service error: {e}"}, status=502)

        try:
            data = r.json()
        except Exception:
            data = {"detail": "invalid response from ML service", "raw": r.text}

        return Response(data, status=r.status_code)


class PredictView(APIView):
    """
    POST /api/predict → Flask /predict 프록시
    - 일반(general): 예측 가능(저장은 안 함)
    - 의사/관리자: body에 patient_id 포함 시 해당 환자로 예측 저장
    """
    def post(self, request):
        minimal = _is_minimal(request)
        timeout = getattr(settings, "ML_SERVICE_TIMEOUT", 10)

        # Flask로 프록시
        try:
            r = requests.post(
                _ml_url("/predict"),
                params={"minimal": "1" if minimal else "0"},
                json=request.data,
                headers=_ml_headers(),
                timeout=timeout,
            )
        except requests.Timeout:
            return Response({"detail": "ML service timeout"}, status=504)
        except requests.ConnectionError:
            return Response({"detail": "ML service unreachable"}, status=503)
        except Exception as e:
            return Response({"detail": f"ML service error: {e}"}, status=502)

        # 응답 파싱
        try:
            data = r.json()
        except Exception:
            data = {"detail": "invalid response from ML service", "raw": r.text}

        # 성공 시 (의사/관리자 + patient_id 있으면) 저장
        if r.status_code == 200 and Patient is not None and Prediction is not None:
            patient_id = request.data.get("patient_id")
            if patient_id:
                # 역할 검사
                can_save = False
                user = getattr(request, "user", None)
                if user and getattr(user, "is_authenticated", False):
                    profile = getattr(user, "profile", None)
                    if profile and profile.role in ("doctor", "admin"):
                        can_save = True

                if can_save:
                    features_payload = None
                    if "rows" in request.data:
                        features_payload = request.data["rows"]
                    elif "values" in request.data and "order" in request.data:
                        features_payload = {"values": request.data["values"], "order": request.data["order"]}
                    elif "matrix" in request.data and "order" in request.data:
                        features_payload = {"matrix": request.data["matrix"], "order": request.data["order"]}

                    if features_payload is not None:
                        try:
                            patient = Patient.objects.get(id=patient_id)
                            Prediction.objects.create(
                                patient=patient,
                                features_json=features_payload,
                                result=data,
                            )
                        except Patient.DoesNotExist:
                            pass

        return Response(data, status=r.status_code)
