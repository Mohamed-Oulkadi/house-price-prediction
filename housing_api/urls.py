from django.urls import path
from .views import HouseListView, HouseDetailView, PredictView, ModelStatusView, ModelRetrainView

urlpatterns = [
    path("houses/",        HouseListView.as_view(),   name="house-list"),
    path("houses/<str:pk>/", HouseDetailView.as_view(), name="house-detail"),
    path("predict/",       PredictView.as_view(),     name="predict"),
    path("model/status/",  ModelStatusView.as_view(), name="model-status"),
    path("model/retrain/", ModelRetrainView.as_view(), name="model-retrain"),
]