import django_filters

from apps.common.enums import TriggeredBy
from apps.ledger.models import ExpenseKind, Operation, OperationType


class OperationFilter(django_filters.FilterSet):
    type = django_filters.MultipleChoiceFilter(choices=OperationType.choices)
    expense_kind = django_filters.ChoiceFilter(choices=ExpenseKind.choices)
    triggered_by = django_filters.MultipleChoiceFilter(choices=TriggeredBy.choices)
    store = django_filters.NumberFilter(field_name="store_id")
    product = django_filters.NumberFilter(field_name="lines__product_id", distinct=True)
    day_from = django_filters.NumberFilter(field_name="game_day", lookup_expr="gte")
    day_to = django_filters.NumberFilter(field_name="game_day", lookup_expr="lte")
    rule = django_filters.NumberFilter(field_name="rule_id")
    purchase_order = django_filters.NumberFilter(field_name="purchase_order_id")

    class Meta:
        model = Operation
        fields = (
            "type",
            "expense_kind",
            "triggered_by",
            "store",
            "product",
            "day_from",
            "day_to",
            "rule",
            "purchase_order",
        )
