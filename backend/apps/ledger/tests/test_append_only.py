"""Журнал только для добавления: запрет через модель, QuerySet и триггер PostgreSQL (сырой SQL)."""

from decimal import Decimal

import pytest
from django.db import IntegrityError, connection, transaction

from apps.common.errors import ImmutableRecordError
from apps.ledger.models import Operation, OperationLine, OperationType, OwnerWallet, OwnerWithdrawal
from conftest import make_operation

pytestmark = pytest.mark.django_db


# --- Уровень модели / ORM -----------------------------------------------------------------


def test_operation_can_be_created(operation):
    assert Operation.objects.filter(pk=operation.pk).exists()


def test_operation_save_after_create_is_forbidden(operation):
    operation.comment = "подделка"
    with pytest.raises(ImmutableRecordError):
        operation.save()


def test_operation_instance_delete_is_forbidden(operation):
    with pytest.raises(ImmutableRecordError):
        operation.delete()


def test_operation_queryset_update_is_forbidden(operation):
    with pytest.raises(ImmutableRecordError):
        Operation.objects.filter(pk=operation.pk).update(comment="подделка")


def test_operation_queryset_delete_is_forbidden(operation):
    with pytest.raises(ImmutableRecordError):
        Operation.objects.filter(pk=operation.pk).delete()


def test_operation_bulk_update_is_forbidden(operation):
    operation.comment = "подделка"
    with pytest.raises(ImmutableRecordError):
        Operation.objects.bulk_update([operation], ["comment"])


def test_line_save_update_delete_are_forbidden(operation_line):
    operation_line.qty = 999
    with pytest.raises(ImmutableRecordError):
        operation_line.save()
    with pytest.raises(ImmutableRecordError):
        operation_line.delete()
    with pytest.raises(ImmutableRecordError):
        OperationLine.objects.filter(pk=operation_line.pk).update(qty=999)


def test_related_manager_cannot_delete_lines(operation, operation_line):
    with pytest.raises(ImmutableRecordError):
        operation.lines.all().delete()


def test_orm_attempts_left_data_untouched(operation, operation_line):
    for attempt in (
        lambda: Operation.objects.all().update(comment="x"),
        lambda: Operation.objects.all().delete(),
        lambda: OperationLine.objects.all().update(qty=1),
    ):
        with pytest.raises(ImmutableRecordError):
            attempt()

    operation.refresh_from_db()
    operation_line.refresh_from_db()
    assert operation.comment == ""
    assert operation_line.qty == 10


# --- Уровень БД: триггер ловит сырой SQL ---------------------------------------------------


def _raw(sql: str, params: list) -> None:
    with connection.cursor() as cursor:
        cursor.execute(sql, params)


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE ledger_operation SET comment = 'x' WHERE id = %s",
        "DELETE FROM ledger_operation WHERE id = %s",
    ],
)
def test_raw_sql_on_operation_blocked_by_trigger(operation, statement):
    with pytest.raises(IntegrityError, match="только для добавления"), transaction.atomic():
        _raw(statement, [operation.pk])

    assert Operation.objects.filter(pk=operation.pk, comment="").exists()


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE ledger_operationline SET qty = 999, stock_after = stock_before + 999 WHERE id = %s",
        "DELETE FROM ledger_operationline WHERE id = %s",
    ],
)
def test_raw_sql_on_operation_line_blocked_by_trigger(operation_line, statement):
    with pytest.raises(IntegrityError, match="только для добавления"), transaction.atomic():
        _raw(statement, [operation_line.pk])

    operation_line.refresh_from_db()
    assert operation_line.qty == 10


def test_raw_sql_on_owner_withdrawal_blocked_by_trigger(store):
    wallet = OwnerWallet.objects.create(game=store.game)
    op = make_operation(
        store,
        type=OperationType.OWNER_WITHDRAWAL,
        amount=Decimal("-50.00"),
        cash_before=Decimal("100.00"),
        cash_after=Decimal("50.00"),
    )
    withdrawal = OwnerWithdrawal.objects.create(
        wallet=wallet, operation=op, amount=Decimal("50.00"), game_day=1
    )

    for statement in (
        "UPDATE ledger_ownerwithdrawal SET amount = 1 WHERE id = %s",
        "DELETE FROM ledger_ownerwithdrawal WHERE id = %s",
    ):
        with pytest.raises(IntegrityError, match="только для добавления"), transaction.atomic():
            _raw(statement, [withdrawal.pk])


def test_raw_insert_is_allowed(store):
    """Триггер запрещает только UPDATE/DELETE — вставка (добавление) работает."""
    _raw(
        "INSERT INTO ledger_operation (game_id, store_id, type, expense_kind, game_day, created_at,"
        " amount, cash_before, cash_after, triggered_by, comment)"
        " VALUES (%s, %s, 'CAPITAL_INIT', '', 1, now(), 10, 0, 10, 'SYSTEM', '')",
        [store.game_id, store.pk],
    )
    assert Operation.objects.count() == 1


# --- Admin: только просмотр -----------------------------------------------------------------


def test_admin_operation_is_view_only(admin_client, operation):
    base = "/admin/ledger/operation/"

    assert admin_client.get(base).status_code == 200
    assert admin_client.get(f"{base}{operation.pk}/change/").status_code == 200  # просмотр
    assert admin_client.get(f"{base}add/").status_code == 403
    assert admin_client.post(f"{base}{operation.pk}/change/", {"comment": "x"}).status_code == 403
    assert admin_client.post(f"{base}{operation.pk}/delete/", {"post": "yes"}).status_code == 403

    operation.refresh_from_db()
    assert operation.comment == ""


def test_admin_operation_line_is_view_only(admin_client, operation_line):
    base = "/admin/ledger/operationline/"

    assert admin_client.get(f"{base}add/").status_code == 403
    assert (
        admin_client.post(f"{base}{operation_line.pk}/delete/", {"post": "yes"}).status_code == 403
    )
