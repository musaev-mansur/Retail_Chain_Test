"""Проверка баланса: скриптовые игроки с разными стратегиями на нескольких seed.

Запуск (из корня репозитория, стек запущен):

    docker compose exec -T backend python manage.py shell < scripts/balance_check.py

Переменные окружения (`docker compose exec -e ИМЯ=значение ...`):
    BALANCE_SEEDS  seed'ы через запятую (по умолчанию 1,2,3,4,5)
    BALANCE_DAYS   предел дней на партию (по умолчанию 120)
    BALANCE_TRACE  1 — печатать каждый день стратегии smart (касса, выручка, расходы, остатки)

Стратегии:
    smart  — каждый день дозакупка до вместимости, но не больше запаса на COVER_DAYS дня
             ожидаемого спроса (в пределах денег, с резервом на расходы),
             расширение сразу при выполненных условиях, после него — заполнение ассортимента
             самыми выгодными товарами этапа;
    rules  — как smart в ларьке; после расширения — одно автоправило «все товары»
             (UP_TO_COVER на RULE_COVER_DAYS дн., порог RULE_THRESHOLD, PARTIAL, резерв
             на 2 дня расходов) вместо ручной дозакупки;
    lazy   — ничего не делает: стартовый товар распродаётся, дальше только расходы;
    greedy — каждый день забирает все деньги из кассы себе.
Цель (фаза 4): smart — магазин за ~10–20 дней, сеть за ~40–70; lazy и greedy — банкротство.

Партии играются через те же сервисы, что и UI, внутри транзакции с откатом:
БД разработки не меняется.
"""

import math
import os
import statistics
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum

from apps.automation.services.rules import create_rule
from apps.catalog.models import Product
from apps.common.enums import Stage
from apps.game.models import Game
from apps.game.services.day_cycle import next_day
from apps.game.services.lifecycle import create_new_game
from apps.game.services.progression import evaluate_progression, upgrade_stage
from apps.ledger.models import LostSale
from apps.ledger.services.withdrawals import withdraw
from apps.procurement.services.orders import OrderItem, accept_order, create_order
from apps.stores.models import Store, StoreProduct
from apps.stores.services.assortment import add_product
from config.settings import game_rules as rules

SEEDS = [int(s) for s in os.environ.get("BALANCE_SEEDS", "1,2,3,4,5").split(",")]
MAX_DAYS = int(os.environ.get("BALANCE_DAYS", "120"))
TRACE = os.environ.get("BALANCE_TRACE") == "1"
STAGE_ORDER = [Stage.KIOSK, Stage.SHOP, Stage.CHAIN]
# Запас на N дней ожидаемого спроса. Без этого «до вместимости» в магазине (полка 250 шт.)
# съедает весь бюджет на 1–2 дорогих товара, остальные полки пустеют — спираль дефицита.
COVER_DAYS = 3
# Правило стратегии rules: порог должен быть ниже цели запаса самого медленного товара
# (кофе: 3 × 3.0 × 4 дня = 36 > 30), иначе правило пропускает его (TARGET_BELOW_THRESHOLD).
RULE_THRESHOLD = 30
RULE_COVER_DAYS = 4


def value(product: Product) -> Decimal:
    """Приоритет товара: ожидаемая маржа в день."""
    return (product.base_sale_price - product.purchase_price) * product.base_demand


def fill_assortment(game: Game, store: Store) -> None:
    limit = rules.STAGE_PARAMS[game.stage].max_products
    have = set(
        StoreProduct.objects.filter(store=store, is_active=True).values_list(
            "product_id", flat=True
        )
    )
    stages = STAGE_ORDER[: STAGE_ORDER.index(Stage(game.stage)) + 1]
    candidates = sorted(
        Product.objects.filter(available_from_stage__in=stages).exclude(id__in=have),
        key=value,
        reverse=True,
    )
    for product in candidates[: max(0, limit - len(have))]:
        add_product(store_id=store.id, product_id=product.id)


def restock(game: Game, store: Store) -> None:
    store.refresh_from_db()
    reserve = (store.daily_rent + store.daily_salary) * 2 + rules.DELIVERY_FEE
    budget = store.cash_balance - reserve
    items = []
    shelf = StoreProduct.objects.filter(store=store, is_active=True).select_related("product")
    flow = rules.STAGE_PARAMS[game.stage].customer_flow_multiplier
    for sp in sorted(shelf, key=lambda sp: value(sp.product), reverse=True):
        target = min(sp.capacity, math.ceil(sp.product.base_demand * flow * COVER_DAYS))
        want = target - sp.stock
        if want <= 0 or budget <= 0:
            continue
        qty = min(want, int(budget // sp.product.purchase_price))
        if qty > 0:
            items.append(OrderItem(sp.product_id, qty))
            budget -= qty * sp.product.purchase_price
    if items:
        accept_order(order_id=create_order(store_id=store.id, items=items).id)


def play(seed: int, strategy: str) -> dict:
    result = {"shop": None, "chain": None, "bankrupt": None, "days": 0}
    with transaction.atomic():
        game = create_new_game(seed=seed)
        for _ in range(MAX_DAYS):
            game.refresh_from_db()
            store = Store.objects.filter(game=game).order_by("id").first()
            if strategy in ("smart", "rules"):
                if evaluate_progression(game).all_met:
                    upgrade = upgrade_stage()
                    result[upgrade.to_stage.lower()] = game.current_day
                    game.refresh_from_db()
                    if game.stage == Stage.CHAIN:
                        break
                    fill_assortment(game, store)
                    if strategy == "rules":
                        create_rule(
                            store_id=store.id,
                            product_id=None,
                            threshold=RULE_THRESHOLD,
                            action="UP_TO_COVER",
                            cover_days=RULE_COVER_DAYS,
                            on_insufficient_funds="PARTIAL",
                            reserve_days=2,
                        )
                        restock(game, store)  # первая закупка новых товаров — вручную
                if strategy == "smart" or game.stage == Stage.KIOSK:
                    restock(game, store)
            elif strategy == "greedy":
                store.refresh_from_db()
                if store.cash_balance > 0:
                    withdraw(store_id=store.id, amount=store.cash_balance)
            summary = next_day()
            result["days"] = summary.day
            if TRACE and strategy == "smart":
                shelf = StoreProduct.objects.filter(store=store, is_active=True)
                print(
                    f"    день {summary.day:>3} {game.stage:<5} касса {summary.cash_after:>10} | "
                    f"покуп. {summary.customers.total:>3}, "
                    f"продано {summary.customers.units_sold:>4}, "
                    f"упущено {summary.customers.units_lost:>4} | выручка {summary.revenue:>9}, "
                    f"себест. {summary.cogs:>9}, расходы {summary.expenses_total:>8} "
                    f"(дост. {summary.expenses['DELIVERY']}) = {summary.result:>9} | "
                    f"товаров {shelf.count()}, "
                    f"на складе {sum(shelf.values_list('stock', flat=True))}"
                )
            if summary.bankrupt:
                result["bankrupt"] = summary.day
                break
        game.refresh_from_db()
        store = Store.objects.filter(game=game).order_by("id").first()
        result["cash"] = store.cash_balance
        result["status"] = game.status
        shop_from = result["shop"] or MAX_DAYS + 1
        result["lost_shop"] = (
            LostSale.objects.filter(store__game=game, game_day__gte=shop_from).aggregate(
                s=Sum("qty")
            )["s"]
            or 0
        )
        transaction.set_rollback(True)  # партия бота не остаётся в БД
    return result


def fmt(value) -> str:
    return "—" if value is None else str(value)


print(
    f"Параметры: SHOP касса ≥ {rules.SHOP_UPGRADE.min_cash}, дней ≥ {rules.SHOP_UPGRADE.min_days}, "
    f"плата {rules.SHOP_UPGRADE.fee}; CHAIN касса ≥ {rules.CHAIN_UPGRADE.min_cash}; "
    f"ларёк: поток ×{rules.STAGE_PARAMS[Stage.KIOSK].customer_flow_multiplier}, "
    f"полка {rules.STAGE_PARAMS[Stage.KIOSK].capacity_per_product}, аренда "
    f"{rules.STAGE_PARAMS[Stage.KIOSK].daily_rent}; магазин: поток "
    f"×{rules.STAGE_PARAMS[Stage.SHOP].customer_flow_multiplier}, аренда+зарплата "
    f"{rules.STAGE_PARAMS[Stage.SHOP].daily_rent + rules.STAGE_PARAMS[Stage.SHOP].daily_salary}; "
    f"доставка {rules.DELIVERY_FEE}; лимит дней {MAX_DAYS}"
)
summary_rows = {}
for strategy in ("smart", "rules", "lazy", "greedy"):
    rows = []
    for seed in SEEDS:
        r = play(seed, strategy)
        rows.append(r)
        print(
            f"  {strategy:<6} seed {seed:>3}: магазин день {fmt(r['shop']):>3} | сеть день "
            f"{fmt(r['chain']):>3} | банкротство день {fmt(r['bankrupt']):>3} | "
            f"дней {r['days']:>3} | "
            f"касса {r['cash']}"
        )
    summary_rows[strategy] = rows


def stats(values: list) -> str:
    present = [v for v in values if v is not None]
    if not present:
        return "не достигнут"
    tail = "" if len(present) == len(values) else f" (в {len(present)} из {len(values)})"
    return f"мин {min(present)}, медиана {statistics.median(present):g}, макс {max(present)}{tail}"


print("ИТОГ:")
for strategy in ("smart", "rules"):
    rows = summary_rows[strategy]
    print(
        f"  {strategy}: магазин — {stats([r['shop'] for r in rows])}; "
        f"сеть — {stats([r['chain'] for r in rows])}; "
        f"банкротств {sum(r['bankrupt'] is not None for r in rows)}; "
        f"упущено в магазине (медиана) {statistics.median(r['lost_shop'] for r in rows):g} шт."
    )
for strategy in ("lazy", "greedy"):
    rows = summary_rows[strategy]
    print(f"  {strategy}: банкротство — {stats([r['bankrupt'] for r in rows])}")
