from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.ledger.api.views import OperationViewSet, SaleView, WithdrawalView

router = DefaultRouter()
router.register("operations", OperationViewSet, basename="operation")

urlpatterns = [
    path("sales/", SaleView.as_view(), name="sale"),
    path("withdrawals/", WithdrawalView.as_view(), name="withdrawal"),
    *router.urls,
]
