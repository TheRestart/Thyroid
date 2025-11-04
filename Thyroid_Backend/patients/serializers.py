# patients/serializers.py
from rest_framework import serializers
from .models import Patient, Prediction

class PredictionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Prediction
        fields = ("id","patient","features_json","result","predicted_at")
        read_only_fields = ("id","predicted_at")
        

# class PatientSerializer(serializers.ModelSerializer):
#     # 필요 시 detail에서 예측까지 같이 보고 싶을 때 사용
#     predictions = PredictionSerializer(many=True, read_only=True)
    
#     class Meta:
#         model = Patient
#         fields = ("id","name","birth_date","sex","created_by","created_at")
#         read_only_fields = ("id","created_by","created_at")        


# patients/serializers.py
from rest_framework import serializers
from .models import Patient, Prediction

class PredictionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Prediction
        fields = ["id", "patient", "features_json", "result", "predicted_at"]

class PatientSerializer(serializers.ModelSerializer):
    # Patient.predictions (related_name) 를 중첩으로 노출
    predictions = PredictionSerializer(many=True, read_only=True)

    class Meta:
        model = Patient
        fields = [
            "id",
            "name",
            "birth_date",
            "sex",
            "created_by",
            "created_at",
            "predictions",
        ]
        read_only_fields = ["created_by", "created_at", "predictions"]
