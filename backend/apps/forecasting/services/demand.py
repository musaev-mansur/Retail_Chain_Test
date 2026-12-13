"""Ожидаемый спрос товара в точке, шт./день — ЕДИНСТВЕННАЯ функция для решений «сколько заказать».

Если по товару уже есть адаптивный прогноз (DemandForecast, обновляется в конце каждого дня) —
берётся он. Пока данных нет — model_demand(): базовый спрос × модификатор цены × поток этапа
(та же модель, по которой генерируются покупатели). С неё же стартует и к ней же сбрасывается
прогноз адаптации.
"""

from decimal import ROUND_HALF_UP, Decimal

from apps.forecasting.models import DemandForecast
from apps.game.models import Game
from apps.game.services.customers import price_modifier
from apps.stores.models import StoreProduct
from config.settings import game_rules as rules

DEMAND_QUANT = Decimal("0.01")


def expected_demand(store_product: StoreProduct, game: Game) -> Decimal:
    """Ожидаемый спрос (шт./день): прогноз адаптации, а без него — базовая модель."""
    forecast = (
        DemandForecast.objects.filter(
            store_id=store_product.store_id, product_id=store_product.product_id
        )
        .values_list("forecast", flat=True)
        .first()
    )
    if forecast is not None:
        return forecast.quantize(DEMAND_QUANT, rounding=ROUND_HALF_UP)
    return model_demand(store_product, game)


def model_demand(store_product: StoreProduct, game: Game) -> Decimal:
    """Спрос по модели игры: базовый спрос × модификатор цены × поток покупателей этапа."""
    product = store_product.product
    modifier = Decimal(str(price_modifier(product.base_sale_price, store_product.sale_price)))
    flow = rules.STAGE_PARAMS[game.stage].customer_flow_multiplier
    return (product.base_demand * modifier * flow).quantize(DEMAND_QUANT, rounding=ROUND_HALF_UP)
