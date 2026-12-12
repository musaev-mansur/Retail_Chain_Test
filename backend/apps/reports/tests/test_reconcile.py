"""Сверка (инвариант 5): пересчёт касс, остатков, кошелька и avg_cost из журнала."""

from decimal import Decimal

import pytest

from apps.common.errors import InsufficientFunds, InsufficientStock
from apps.ledger.models import OwnerWallet
from apps.ledger.services.expenses import charge_daily_expenses
from apps.procurement.services.orders import OrderItem, accept_order, create_order
from apps.reports.services.reconcile import reconcile
from apps.stores.models import Store, StoreProduct
from conftest import pid, restock, sell, withdraw

pytestmark = pytest.mark.django_db


def _mixed_series(game, store) -> None:
    """Продажи, поставки по разным ценам, изъятия, расходы и отклонённые операции."""
    sell(store, {"water": 5, "gum": 3})
    restock(store, {"water": 10, "chips": 5})
    sell(store, {"chips": 7})
    withdraw(store, "2000.00")
    charge_daily_expenses(game_id=game.id)
    with pytest.raises(InsufficientStock):
        sell(store, {"soda": 999})
    with pytest.raises(InsufficientFunds):
        withdraw(store, "999999.00")
    big = create_order(store_id=store.id, items=[OrderItem(product_id=pid("soda"), qty=40)])
    withdraw(store, str(Store.objects.get(pk=store.pk).cash_balance - Decimal("100.00")))
    assert not accept_order(order_id=big.id).accepted  # отклонена: не хватает денег
    sell(store, {"soda": 2, "chocolate-bar": 4})


def test_reconcile_zero_after_mixed_operations(new_game, kiosk):
    _mixed_series(new_game, kiosk)

    report = reconcile(new_game)

    assert report.ok, report.discrepancies
    assert report.discrepancies == []
    assert report.operations_count > 10


def test_reconcile_detects_tampered_cash(new_game, kiosk):
    Store.objects.filter(pk=kiosk.pk).update(cash_balance=Decimal("1.00"))

    report = reconcile(new_game)

    assert not report.ok
    [d] = report.discrepancies
    assert d.kind == "CASH"
    assert (d.expected, d.actual) == ("11825.00", "1.00")


def test_reconcile_detects_tampered_stock(new_game, kiosk):
    StoreProduct.objects.filter(store=kiosk, product__code="water").update(stock=29)

    kinds = {d.kind for d in reconcile(new_game).discrepancies}

    assert "STOCK" in kinds


def test_reconcile_detects_tampered_avg_cost(new_game, kiosk):
    StoreProduct.objects.filter(store=kiosk, product__code="water").update(avg_cost=Decimal("21"))

    [d] = reconcile(new_game).discrepancies

    assert d.kind == "AVG_COST"
    assert (d.expected, d.actual) == ("20.0000", "21.0000")


def test_reconcile_detects_tampered_owner_wallet(new_game, kiosk):
    withdraw(kiosk, "100.00")
    OwnerWallet.objects.filter(game=new_game).update(balance=Decimal("150.00"))

    [d] = reconcile(new_game).discrepancies

    assert d.kind == "OWNER_WALLET"
