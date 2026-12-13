from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.forecasting.api.views import (
    AdaptationLogViewSet,
    AdaptationResetView,
    DemandForecastViewSet,
)

router = DefaultRouter()
router.register("forecasts", DemandForecastViewSet, basename="forecast")
router.register("adaptation-logs", AdaptationLogViewSet, basename="adaptation-log")

urlpatterns = [
    path("adaptation/reset/", AdaptationResetView.as_view(), name="adaptation-reset"),
    *router.urls,
]
