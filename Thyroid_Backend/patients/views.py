# patients/views.py
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from .models import Patient, Prediction
from .serializers import PatientSerializer, PredictionSerializer
from accounts.permissions import IsDoctorOrAdmin, IsAdmin

# 환자 CRUD
class PatientListCreateView(generics.ListCreateAPIView):
    queryset = Patient.objects.all().order_by("-id")
    serializer_class = PatientSerializer
    permission_classes = [IsAuthenticated, IsDoctorOrAdmin]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

class PatientRetrieveUpdateDeleteView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Patient.objects.all()
    serializer_class = PatientSerializer
    permission_classes = [IsAuthenticated, IsDoctorOrAdmin]

# 특정 환자 예측 목록
class PatientPredictionsView(generics.ListAPIView):
    serializer_class = PredictionSerializer
    permission_classes = [IsAuthenticated, IsDoctorOrAdmin]
    def get_queryset(self):
        return Prediction.objects.filter(patient_id=self.kwargs["patient_id"]).order_by("-id")

class PredictionListCreateView(generics.ListCreateAPIView):
    queryset = Prediction.objects.all().order_by("-id")
    serializer_class = PredictionSerializer
    permission_classes = [IsAuthenticated, IsDoctorOrAdmin]

class PredictionRetrieveUpdateDeleteView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Prediction.objects.all()
    serializer_class = PredictionSerializer
    permission_classes = [IsAuthenticated, IsDoctorOrAdmin]
