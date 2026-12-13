from rest_framework.routers import DefaultRouter

from apps.automation.api.views import AutomationRuleViewSet, RuleTriggerLogViewSet

router = DefaultRouter()
router.register("rules", AutomationRuleViewSet, basename="rule")
router.register("rule-logs", RuleTriggerLogViewSet, basename="rule-log")

urlpatterns = router.urls
