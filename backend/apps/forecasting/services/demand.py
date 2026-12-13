"""Ожидаемый спрос товара в точке, шт./день — ЕДИНСТВЕННАЯ функция для решений «сколько заказать».

Сейчас (фаза 5): базовый спрос × модификатор цены × поток покупателей этапа — та же модель, по
которой генерируются покупатели (game.services.customers). В фазе 6 здесь будет адаптивный прогноз
(DemandForecast) — замена только в этом модуле; автоправила, подсказки и бот баланса не меняются.
"""

from decimal import ROUND_HALF_UP, Decimal

from apps.game.models import Game
from apps.game.services.customers import price_modifier
from apps.stores.models import StoreProduct
from config.settings import game_rules as rules

DEMAND_QUANT = Decimal("0.01")


def expected_demand(store_product: StoreProduct, game: Game) -> Decimal:
    """Ожидаемый спрос (шт./день) по товару точки при текущей цене и этапе."""
    product = store_product.product
    modifier = Decimal(str(price_modifier(product.base_sale_price, store_product.sale_price)))
    flow = rules.STAGE_PARAMS[game.stage].customer_flow_multiplier
    return (product.base_demand * modifier * flow).quantize(DEMAND_QUANT, rounding=ROUND_HALF_UP)
