from rest_framework.routers import DefaultRouter

from apps.stores.api.views import ProductViewSet, StoreProductViewSet, StoreViewSet

router = DefaultRouter()
router.register("stores", StoreViewSet, basename="store")
router.register("store-products", StoreProductViewSet, basename="store-product")
router.register("products", ProductViewSet, basename="product")

urlpatterns = router.urls
