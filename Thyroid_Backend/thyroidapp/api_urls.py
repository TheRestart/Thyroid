from django.urls import path
from .api_views import SchemaView, DataRequestView, PredictView

urlpatterns = [
    path("schema", SchemaView.as_view(), name="api-schema"),
    path("data", DataRequestView.as_view(), name="api-data"),
    path("predict", PredictView.as_view(), name="api-predict"),
]
