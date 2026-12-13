"""Генератор покупателей: детерминизм, модель спроса, влияние цены (без БД)."""

import statistics
from decimal import Decimal

import pytest

from apps.game.services.customers import (
    Offer,
    day_rng,
    expected_demand,
    generate_customers,
    poisson,
    price_modifier,
)

WATER = Offer(1, "water", Decimal("14"), Decimal("40.00"), Decimal("40.00"))
GUM = Offer(7, "gum", Decimal("9"), Decimal("35.00"), Decimal("35.00"))


def _with_price(offer: Offer, price: str) -> Offer:
    return Offer(
        offer.product_id, offer.code, offer.base_demand, offer.base_sale_price, Decimal(price)
    )


def test_same_seed_day_store_gives_same_customers():
    a = generate_customers(day_rng(42, 5, 1), [WATER, GUM], Decimal("1"))
    b = generate_customers(day_rng(42, 5, 1), [WATER, GUM], Decimal("1"))
    assert a == b


@pytest.mark.parametrize(("seed", "day", "store"), [(43, 5, 1), (42, 6, 1), (42, 5, 2)])
def test_different_seed_day_or_store_changes_customers(seed, day, store):
    base = generate_customers(day_rng(42, 5, 1), [WATER, GUM], Decimal("1"))
    other = generate_customers(day_rng(seed, day, store), [WATER, GUM], Decimal("1"))
    assert base != other


def test_offer_order_does_not_matter():
    a = generate_customers(day_rng(1, 1, 1), [WATER, GUM], Decimal("1"))
    b = generate_customers(day_rng(1, 1, 1), [GUM, WATER], Decimal("1"))
    assert a == b


def test_rng_is_stable_across_interpreter_runs():
    """Закреплённое значение: seed выводится через sha256, а не через hash() (тот рандомизирован
    между запусками через PYTHONHASHSEED). Значение проверено при разных PYTHONHASHSEED."""
    assert day_rng(42, 1, 1).getrandbits(32) == 2630542004


def test_price_modifier():
    assert price_modifier(Decimal("40"), Decimal("40")) == 1.0
    assert price_modifier(Decimal("40"), Decimal("80")) == pytest.approx(0.5**1.5)
    assert price_modifier(Decimal("40"), Decimal("20")) == pytest.approx(2**1.5)
    assert price_modifier(Decimal("40"), Decimal("4000")) == pytest.approx(0.01**1.5)  # без нижней
    assert price_modifier(Decimal("40"), Decimal("1000000")) < 1e-6  # границы: спрос → 0
    assert price_modifier(Decimal("40"), Decimal("1")) == 3.0  # верхняя граница


def test_expected_units_match_base_demand():
    """Модель: средние продажи товара в шт./день ≈ его базовый спрос."""
    units = [
        sum(
            b.get(WATER.product_id, 0)
            for b in generate_customers(day_rng(s, 1, 1), [WATER], Decimal("1"))
        )
        for s in range(400)
    ]
    assert statistics.mean(units) == pytest.approx(14, rel=0.08)


def test_basket_size_within_limits():
    for s in range(50):
        for basket in generate_customers(day_rng(s, 1, 1), [WATER, GUM], Decimal("1"), 3):
            assert 1 <= sum(basket.values()) <= 3


def test_higher_price_reduces_customers_statistically():
    """Повышение цены снижает среднее число покупателей (на 300 seed'ах)."""

    def mean_customers(price: str) -> float:
        offers = [_with_price(WATER, price), GUM]
        return statistics.mean(
            len(generate_customers(day_rng(s, 1, 1), offers, Decimal("1"))) for s in range(300)
        )

    base, high = mean_customers("40.00"), mean_customers("60.00")
    assert high < base * 0.85
    # и согласуется с моделью: спрос воды падает в (40/60)^1.5 раза
    expected_ratio = (expected_demand(_with_price(WATER, "60"), Decimal("1")) + 9) / (14 + 9)
    assert high / base == pytest.approx(expected_ratio, rel=0.1)


def test_stage_multiplier_increases_flow():
    def mean_customers(flow: str) -> float:
        return statistics.mean(
            len(generate_customers(day_rng(s, 1, 1), [WATER, GUM], Decimal(flow)))
            for s in range(200)
        )

    assert mean_customers("2.5") > mean_customers("1.0") * 2


def test_poisson_mean_and_zero():
    rng = day_rng(7, 7, 7)
    assert poisson(rng, 0) == 0
    samples = [poisson(rng, 45.0) for _ in range(2000)]  # λ > 30 — проверка «кусков»
    assert statistics.mean(samples) == pytest.approx(45, rel=0.03)
    assert statistics.variance(samples) == pytest.approx(45, rel=0.15)


def _sales_for_5_days(kiosk, price_factor: int) -> tuple[int, Decimal, Decimal]:
    from apps.game.services.day_cycle import simulate
    from apps.ledger.models import OperationLine, OperationType
    from apps.stores.models import StoreProduct

    for sp in StoreProduct.objects.filter(store=kiosk).select_related("product"):
        sp.sale_price = sp.product.base_sale_price * price_factor
        sp.save(update_fields=["sale_price"])
    kiosk.refresh_from_db()
    cash_before = kiosk.cash_balance
    result = simulate(days=5)
    kiosk.refresh_from_db()
    sold = -sum(
        OperationLine.objects.filter(
            operation__batch_id=result.batch_id, operation__type=OperationType.SALE
        ).values_list("qty", flat=True)
    )
    return sold, cash_before, kiosk.cash_balance


@pytest.mark.django_db
def test_overpriced_goods_almost_not_bought(kiosk):
    """Цена ×100 от базовой: продаж почти нет, касса не растёт (только расходы)."""
    sold, cash_before, cash_after = _sales_for_5_days(kiosk, 100)

    assert sold <= 2
    assert cash_after < cash_before


@pytest.mark.django_db
def test_normal_price_sells_as_before(kiosk):
    sold, cash_before, cash_after = _sales_for_5_days(kiosk, 1)

    assert sold > 100
    assert cash_after > cash_before
