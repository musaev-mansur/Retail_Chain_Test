from django.urls import path

from apps.reports.api.views import ReconcileView, SummaryView

urlpatterns = [
    path("reports/summary/", SummaryView.as_view(), name="reports-summary"),
    path("reconcile/", ReconcileView.as_view(), name="reconcile"),
]
