"""Игровые параметры (баланс). Все числа игры — здесь; описаны в README.

Деньги — только Decimal. Модуль не импортирует модели, его можно импортировать откуда угодно.
"""

from dataclasses import dataclass
from decimal import Decimal

from apps.common.enums import Stage

# Точность денег и округление — в apps/common/money.py.

# --- Старт партии ---------------------------------------------------------------------------
DEFAULT_SEED = 42
STARTING_CAPITAL = Decimal("15000.00")
STARTING_STORE_NAME = "Ларёк у метро"
# Название точки после расширения ларька до магазина.
SHOP_STORE_NAME = "Магазин у метро"

# Стартовая заявка (проводится обычным PURCHASE, triggered_by=SYSTEM): код товара → количество.
STARTING_ORDER: dict[str, int] = {
    "water": 30,
    "soda": 20,
    "chocolate-bar": 20,
    "chips": 15,
    "gum": 20,
}


# --- Этапы ----------------------------------------------------------------------------------
@dataclass(frozen=True)
class StageParams:
    max_products: int  # сколько разных товаров можно держать в точке
    capacity_per_product: int  # вместимость полки по одному товару, шт.
    daily_rent: Decimal  # аренда за день, на точку
    daily_salary: Decimal  # зарплата за день, на точку
    customer_flow_multiplier: Decimal  # модификатор потока покупателей
    automation_enabled: bool  # доступны ли автоправила
    max_stores: int  # максимум точек


STAGE_PARAMS: dict[str, StageParams] = {
    Stage.KIOSK: StageParams(
        max_products=5,
        capacity_per_product=60,
        daily_rent=Decimal("500.00"),
        daily_salary=Decimal("0.00"),
        customer_flow_multiplier=Decimal("2.5"),
        automation_enabled=False,
        max_stores=1,
    ),
    Stage.SHOP: StageParams(
        max_products=15,
        capacity_per_product=250,
        daily_rent=Decimal("2000.00"),
        daily_salary=Decimal("1500.00"),
        customer_flow_multiplier=Decimal("3.0"),
        automation_enabled=True,
        max_stores=1,
    ),
    Stage.CHAIN: StageParams(
        max_products=15,
        capacity_per_product=250,
        daily_rent=Decimal("2000.00"),
        daily_salary=Decimal("1500.00"),
        customer_flow_multiplier=Decimal("3.0"),
        automation_enabled=True,
        max_stores=5,
    ),
}


# --- Условия переходов ----------------------------------------------------------------------
@dataclass(frozen=True)
class ShopUpgradeRule:
    min_cash: Decimal  # касса точки ≥
    min_days: int  # прожито игровых дней ≥
    fee: Decimal  # плата за апгрейд (UPGRADE, инвестиция)


@dataclass(frozen=True)
class ChainUpgradeRule:
    min_cash: Decimal  # касса точки-инициатора ≥
    profit_window_days: int  # прибыль за последние N дней > 0
    new_store_fee: Decimal  # плата за открытие точки (UPGRADE)
    new_store_working_capital: Decimal  # стартовый оборотный капитал новой точки (CASH_TRANSFER)


SHOP_UPGRADE = ShopUpgradeRule(
    min_cash=Decimal("50000.00"),
    min_days=7,
    fee=Decimal("25000.00"),
)

CHAIN_UPGRADE = ChainUpgradeRule(
    min_cash=Decimal("300000.00"),
    profit_window_days=7,
    new_store_fee=Decimal("150000.00"),
    new_store_working_capital=Decimal("30000.00"),
)

# Функции, которые открываются с этапа (проверка — game.services.progression.require_feature).
FEATURE_STAGES: dict[str, str] = {
    "AUTOMATION": Stage.SHOP,  # автоправила закупки (фаза 5)
    "MULTI_STORE": Stage.CHAIN,  # вторая и следующие точки
}
FEATURE_LABELS: dict[str, str] = {
    "AUTOMATION": "Автоправила закупки",
    "MULTI_STORE": "Несколько точек (сеть)",
}

# --- Закупки --------------------------------------------------------------------------------
DELIVERY_FEE = Decimal("300.00")  # фикс за заявку, отдельная операция EXPENSE/DELIVERY
DELIVERY_LEAD_DAYS = 1  # заявка доставляется в начале следующего дня

# --- Покупатели -----------------------------------------------------------------------------
MAX_ITEMS_PER_CUSTOMER = 3  # покупатель хочет 1..k единиц
# Модификатор спроса от цены: (base_sale_price / sale_price) ** PRICE_ELASTICITY,
# ограниченный диапазоном [PRICE_MODIFIER_MIN, PRICE_MODIFIER_MAX]. Снизу границы нет (0):
# при завышенной цене спрос падает к нулю, иначе выручка росла бы с ценой без предела.
PRICE_ELASTICITY = Decimal("1.5")
PRICE_MODIFIER_MIN = Decimal("0")
PRICE_MODIFIER_MAX = Decimal("3.0")

# --- Симуляция ------------------------------------------------------------------------------
# Предел одного вызова simulate: запрос синхронный, каждый день — своя транзакция.
# Больше — несколькими вызовами (прогресс сохраняется после каждого дня).
MAX_SIMULATE_DAYS = 90

# --- Адаптация ------------------------------------------------------------------------------
DEFAULT_ALPHA = Decimal("0.30")
DEFAULT_COVER_DAYS = 3  # для подсказки «рекомендуемый заказ»

# --- Предупреждения в UI --------------------------------------------------------------------
CASH_WARNING_DAYS = 3  # «касса меньше расходов на N дней вперёд»
LOW_STOCK_DAYS = Decimal("1")  # остаток меньше прогноза на N дней — низкий
