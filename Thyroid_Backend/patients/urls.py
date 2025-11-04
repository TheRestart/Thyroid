# patients/urls.py
from django.urls import path
from .views import (
    PatientListCreateView, PatientRetrieveUpdateDeleteView,
    PatientPredictionsView,
    PredictionListCreateView, PredictionRetrieveUpdateDeleteView,
)

urlpatterns = [
    # 환자 CRUD
    path("",                 PatientListCreateView.as_view()),          # GET list, POST create
    path("<int:pk>",         PatientRetrieveUpdateDeleteView.as_view()),# GET/PUT/PATCH/DELETE

    # 특정 환자의 예측 목록
    path("<int:patient_id>/predictions", PatientPredictionsView.as_view()),

    # (선택) 예측 CRUD(관리자 전용)
    path("predictions/",     PredictionListCreateView.as_view()),
    path("predictions/<int:pk>", PredictionRetrieveUpdateDeleteView.as_view()),
]
