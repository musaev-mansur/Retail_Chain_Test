"""Деньги и себестоимость: единые правила округления.

moving_average_cost() — ЕДИНСТВЕННАЯ формула средней себестоимости. Её вызывают и журнал
(ledger.services.journal), и сверка (reports.services.reconcile): одна функция и одно округление,
поэтому пересчёт из журнала совпадает с кэшем StoreProduct.avg_cost без ложных расхождений.
"""

from decimal import ROUND_HALF_UP, Decimal

MONEY_QUANT = Decimal("0.01")  # суммы денег
COST_QUANT = Decimal("0.0001")  # себестоимость единицы (avg_cost, unit_cost)


def to_money(value: Decimal | int) -> Decimal:
    return Decimal(value).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def to_cost(value: Decimal | int) -> Decimal:
    return Decimal(value).quantize(COST_QUANT, rounding=ROUND_HALF_UP)


def is_money(value: Decimal) -> bool:
    """Ровно два знака после запятой (без потери точности при квантовании)."""
    return value == value.quantize(MONEY_QUANT)


def moving_average_cost(
    stock_before: int, avg_cost_before: Decimal, qty_in: int, unit_cost_in: Decimal
) -> Decimal:
    """Скользящая средняя после прихода qty_in единиц по unit_cost_in.

    avg = (stock × avg + qty × cost) / (stock + qty), округление до 0.0001 (ROUND_HALF_UP).
    Расход товара среднюю не меняет — функция вызывается только для прихода.
    """
    if qty_in <= 0:
        raise ValueError("moving_average_cost вызывается только для прихода (qty_in > 0)")
    if stock_before < 0:
        raise ValueError("stock_before не может быть отрицательным")
    total_value = Decimal(stock_before) * avg_cost_before + Decimal(qty_in) * unit_cost_in
    return to_cost(total_value / Decimal(stock_before + qty_in))


def format_rub(amount: Decimal) -> str:
    """1250.5 → «1 250,50 ₽»; отрицательные — с типографским минусом."""
    value = to_money(amount)
    sign = "−" if value < 0 else ""
    text = f"{abs(value):,.2f}".replace(",", " ").replace(".", ",")
    return f"{sign}{text} ₽"
