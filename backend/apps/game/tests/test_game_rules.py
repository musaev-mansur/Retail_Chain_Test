"""Согласованность игровых параметров между собой и со справочником товаров."""

import json
from decimal import Decimal

from apps.catalog.services.catalog import PRODUCTS_FIXTURE
from apps.common.enums import Stage
from config.settings import game_rules as rules

PRODUCTS = {p["code"]: p for p in json.loads(PRODUCTS_FIXTURE.read_text(encoding="utf-8"))}


def test_every_stage_has_params():
    assert set(rules.STAGE_PARAMS) == set(Stage.values)


def test_money_parameters_are_decimal():
    money = [
        rules.STARTING_CAPITAL,
        rules.DELIVERY_FEE,
        rules.SHOP_UPGRADE.min_cash,
        rules.SHOP_UPGRADE.fee,
        rules.CHAIN_UPGRADE.min_cash,
        rules.CHAIN_UPGRADE.new_store_fee,
        rules.CHAIN_UPGRADE.new_store_working_capital,
        *(p.daily_rent for p in rules.STAGE_PARAMS.values()),
        *(p.daily_salary for p in rules.STAGE_PARAMS.values()),
    ]
    assert all(isinstance(value, Decimal) for value in money)


def test_starting_order_fits_kiosk():
    kiosk = rules.STAGE_PARAMS[Stage.KIOSK]

    assert len(rules.STARTING_ORDER) <= kiosk.max_products
    for code, qty in rules.STARTING_ORDER.items():
        assert code in PRODUCTS, f"товара {code} нет в справочнике"
        assert PRODUCTS[code]["available_from_stage"] == Stage.KIOSK
        assert 0 < qty <= kiosk.capacity_per_product


def test_starting_capital_covers_starting_order_and_first_days():
    kiosk = rules.STAGE_PARAMS[Stage.KIOSK]
    order_cost = sum(
        Decimal(PRODUCTS[code]["purchase_price"]) * qty
        for code, qty in rules.STARTING_ORDER.items()
    )
    reserve = (kiosk.daily_rent + kiosk.daily_salary) * rules.CASH_WARNING_DAYS

    assert order_cost + rules.DELIVERY_FEE + reserve < rules.STARTING_CAPITAL


def test_upgrade_fees_are_affordable_at_threshold():
    assert rules.SHOP_UPGRADE.fee < rules.SHOP_UPGRADE.min_cash
    chain = rules.CHAIN_UPGRADE
    assert chain.new_store_fee + chain.new_store_working_capital < chain.min_cash


def test_stages_grow_monotonically():
    kiosk, shop, chain = (rules.STAGE_PARAMS[s] for s in (Stage.KIOSK, Stage.SHOP, Stage.CHAIN))

    assert kiosk.max_products < shop.max_products <= chain.max_products
    assert kiosk.capacity_per_product < shop.capacity_per_product
    assert kiosk.max_stores == shop.max_stores == 1 < chain.max_stores
    assert not kiosk.automation_enabled and shop.automation_enabled
