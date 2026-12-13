from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

api_patterns = [
    path("", include("apps.common.urls")),
    path("", include("apps.game.api.urls")),
    path("", include("apps.stores.api.urls")),
    path("", include("apps.ledger.api.urls")),
    path("", include("apps.procurement.api.urls")),
    path("", include("apps.reports.api.urls")),
    path("", include("apps.automation.api.urls")),
    path("", include("apps.forecasting.api.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include(api_patterns)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
]
