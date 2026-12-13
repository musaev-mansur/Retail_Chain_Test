import django_filters
from django.db.models import Count, Max, Q, QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.request import Request
from rest_framework.response import Response

from apps.automation.api.serializers import (
    AutomationRuleSerializer,
    RuleTriggerLogSerializer,
    RuleWriteSerializer,
)
from apps.automation.models import (
    AutomationRule,
    RuleTriggerLog,
    SkipReason,
    TriggerResult,
)
from apps.automation.services.rules import create_rule, update_rule
from apps.common.api import error_responses
from apps.game.services.access import get_active_game


def _rule_fields(data: dict) -> dict:
    """Поля сериализатора → аргументы сервиса (product → product_id)."""
    fields = dict(data)
    if "product" in fields:
        fields["product_id"] = fields.pop("product")
    return fields


@extend_schema(tags=["Автоматизация"])
class AutomationRuleViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Автоправила активной партии. Удаления нет — правило выключают (is_active=false)."""

    queryset = AutomationRule.objects.none()  # для схемы; данные — в get_queryset
    serializer_class = AutomationRuleSerializer
    filterset_fields = ("store", "product", "is_active", "action")
    ordering = ("id",)
    http_method_names = ("get", "post", "patch", "head", "options")

    def get_queryset(self) -> QuerySet[AutomationRule]:
        return (
            AutomationRule.objects.filter(store__game=get_active_game())
            .select_related("product")
            .annotate(
                fired_count=Count("trigger_logs__purchase_order", distinct=True),
                last_fired_day=Max(
                    "trigger_logs__game_day",
                    filter=Q(trigger_logs__result=TriggerResult.ORDER_CREATED),
                ),
            )
        )

    def _respond(self, rule: AutomationRule, code: int = status.HTTP_200_OK) -> Response:
        return Response(self.get_serializer(self.get_queryset().get(pk=rule.pk)).data, status=code)

    @extend_schema(
        summary="Создать автоправило",
        description=(
            "Доступно с этапа «Магазин» (иначе 409 FEATURE_LOCKED). Правило на товар перекрывает "
            "правило «все товары»; два активных правила одного уровня — 409 RULE_CONFLICT. "
            "FIXED_QTY требует order_qty, UP_TO_COVER — cover_days."
        ),
        request=RuleWriteSerializer,
        responses={201: AutomationRuleSerializer, **error_responses(400, 404, 409)},
    )
    def create(self, request: Request, *args, **kwargs) -> Response:
        data = RuleWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        fields = _rule_fields(data.validated_data)
        rule = create_rule(store_id=fields.pop("store"), **fields)
        return self._respond(rule, status.HTTP_201_CREATED)

    @extend_schema(
        summary="Изменить / включить / выключить автоправило",
        request=RuleWriteSerializer,
        responses={200: AutomationRuleSerializer, **error_responses(400, 404, 409)},
    )
    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        data = RuleWriteSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        fields = _rule_fields(data.validated_data)
        fields.pop("store", None)  # точку правила не меняем
        rule = update_rule(rule_id=int(kwargs["pk"]), **fields)
        return self._respond(rule)


class RuleTriggerLogFilter(django_filters.FilterSet):
    rule = django_filters.NumberFilter(field_name="rule_id")
    product = django_filters.NumberFilter(field_name="product_id")
    store = django_filters.NumberFilter(field_name="rule__store_id")
    result = django_filters.ChoiceFilter(choices=TriggerResult.choices)
    skip_reason = django_filters.ChoiceFilter(choices=SkipReason.choices)
    day_from = django_filters.NumberFilter(field_name="game_day", lookup_expr="gte")
    day_to = django_filters.NumberFilter(field_name="game_day", lookup_expr="lte")

    class Meta:
        model = RuleTriggerLog
        fields = ("rule", "product", "store", "result", "skip_reason", "day_from", "day_to")


@extend_schema(tags=["Автоматизация"])
class RuleTriggerLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Каждая вечерняя проверка правила по товару: срабатывание (заявка) или пропуск с причиной."""

    queryset = RuleTriggerLog.objects.none()  # для схемы; данные — в get_queryset
    serializer_class = RuleTriggerLogSerializer
    filterset_class = RuleTriggerLogFilter
    search_fields = ("message", "product__name")
    ordering_fields = ("id", "game_day")
    ordering = ("-id",)

    def get_queryset(self) -> QuerySet[RuleTriggerLog]:
        return RuleTriggerLog.objects.filter(rule__store__game=get_active_game()).select_related(
            "product", "purchase_order"
        )
