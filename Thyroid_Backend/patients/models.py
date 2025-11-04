# patients/models.py
from django.db import models
from django.contrib.auth.models import User

class Patient(models.Model):
    name = models.CharField(max_length=100)
    birth_date = models.DateField(null=True, blank=True)
    sex = models.CharField(max_length=1, choices=[("M","남"),("F","여")], blank=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="created_patients")
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return self.name

class Prediction(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="predictions")
    features_json = models.JSONField()      # 입력(스키마 기준)
    result = models.JSONField()             # 예측 결과 (pred/proba/version 등)
    predicted_at = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return f"Pred for {self.patient_id} @ {self.predicted_at}"
