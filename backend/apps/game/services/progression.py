"""Этапы развития: условия перехода с прогрессом, расширение (апгрейд), доступность функций.

KIOSK → SHOP: касса точки ≥ SHOP_UPGRADE.min_cash и прожито ≥ min_days дней; плата fee проводится
  операцией UPGRADE (инвестиция: в результат периода не входит). Точка получает параметры SHOP:
  вид, аренду, зарплату, вместимость полок; растут лимит ассортимента и поток покупателей.
SHOP → CHAIN: касса ≥ CHAIN_UPGRADE.min_cash и прибыль за последние profit_window_days
  завершённых дней > 0. Переход только открывает этап; плата за новую точку — при её открытии
  (фаза 7).
Все числа — в config/settings/game_rules.py; тексты «что откроется» собираются из тех же чисел.
"""

import uuid
from dataclasses import dataclass, field
from decimal import Decimal

from django.db import transaction

from apps.catalog.models import Product
from apps.common.enums import Stage, TriggeredBy
from apps.common.errors import (
    FeatureLocked,
    InsufficientFunds,
    MaxStageReached,
    StageRequirementsNotMet,
    StoreLimitReached,
)
from apps.common.money import format_rub
from apps.game.models import Game
from apps.game.services.access import get_store, is_stage_reached, lock_game_for_action
from apps.ledger.models import Operation, OperationType
from apps.ledger.services.journal import post_operation
from apps.reports.services.summary import build_summary
from apps.stores.models import Store, StoreKind, StoreProduct
from config.settings import game_rules as rules

STAGES = [Stage.KIOSK, Stage.SHOP, Stage.CHAIN]
ZERO = Decimal("0.00")


@dataclass(frozen=True)
class Requirement:
    code: str  # MIN_CASH | MIN_DAYS | PROFIT_WINDOW
    label: str
    unit: str  # money | days
    current: str
    required: str
    met: bool
    percent: int  # 0..100 — для полоски прогресса
    hint: str  # чего не хватает (или «выполнено»)


@dataclass(frozen=True)
class Progression:
    stage: str
    stage_label: str
    next_stage: str | None
    next_stage_label: str | None
    requirements: list[Requirement] = field(default_factory=list)
    upgrade_cost: Decimal = ZERO
    unlocks: list[str] = field(default_factory=list)

    @property
    def is_max(self) -> bool:
        return self.next_stage is None

    @property
    def all_met(self) -> bool:
        return not self.is_max and all(r.met for r in self.requirements)


@dataclass(frozen=True)
class FeatureState:
    code: str
    label: str
    available: bool
    available_from_stage: str
    available_from_label: str


@dataclass(frozen=True)
class UpgradeResult:
    game: Game
    from_stage: str
    to_stage: str
    operations: list[Operation]
    cash_before: Decimal
    cash_after: Decimal
    message: str


# --- Прогресс ------------------------------------------------------------------------------


def next_stage_of(stage: str) -> str | None:
    index = STAGES.index(Stage(stage))
    return STAGES[index + 1] if index + 1 < len(STAGES) else None


def days_played(game: Game) -> int:
    """Полностью прожитые дни: в день 1 ещё ни одного."""
    return game.current_day - 1


def _percent(current: Decimal, required: Decimal) -> int:
    if required <= 0:
        return 100
    return int(min(Decimal(100), max(ZERO, current * 100 / required)))


def _cash_requirement(current: Decimal, required: Decimal, label: str) -> Requirement:
    met = current >= required
    return Requirement(
        code="MIN_CASH",
        label=label,
        unit="money",
        current=str(current),
        required=str(required),
        met=met,
        percent=_percent(current, required),
        hint="выполнено" if met else f"не хватает {format_rub(required - current)}",
    )


def _days_requirement(played: int, required: int) -> Requirement:
    met = played >= required
    return Requirement(
        code="MIN_DAYS",
        label="Прожито игровых дней",
        unit="days",
        current=str(played),
        required=str(required),
        met=met,
        percent=_percent(Decimal(played), Decimal(required)),
        hint="выполнено" if met else f"осталось {required - played} дн.",
    )


def _profit_requirement(game: Game, window: int) -> Requirement:
    played = days_played(game)
    if played < window:
        return Requirement(
            code="PROFIT_WINDOW",
            label=f"Прибыль за последние {window} дней > 0",
            unit="money",
            current="0.00",
            required="0.01",
            met=False,
            percent=_percent(Decimal(played), Decimal(window)),
            hint=f"нужно прожить ещё {window - played} дн. для оценки",
        )
    period = build_summary(game, from_day=game.current_day - window, to_day=game.current_day - 1)
    met = period.result > 0
    return Requirement(
        code="PROFIT_WINDOW",
        label=f"Прибыль за последние {window} дней > 0",
        unit="money",
        current=str(period.result),
        required="0.01",
        met=met,
        percent=100 if met else 0,
        hint="выполнено" if met else f"сейчас {format_rub(period.result)} — нужен плюс",
    )


def _total_cash(game: Game) -> Decimal:
    return sum(Store.objects.filter(game=game).values_list("cash_balance", flat=True), ZERO)


def _unlocks(current: str, target: str) -> list[str]:
    cur, new = rules.STAGE_PARAMS[current], rules.STAGE_PARAMS[target]
    new_products = Product.objects.filter(available_from_stage=target).count()
    items = []
    if new.max_products > cur.max_products:
        items.append(f"До {new.max_products} товаров в ассортименте (сейчас {cur.max_products})")
    if new_products:
        items.append(f"Новые товары в справочнике: {new_products}")
    if new.capacity_per_product > cur.capacity_per_product:
        items.append(
            f"Вместимость полки {new.capacity_per_product} шт. (сейчас {cur.capacity_per_product})"
        )
    if new.customer_flow_multiplier > cur.customer_flow_multiplier:
        items.append(
            f"Поток покупателей ×{new.customer_flow_multiplier} "
            f"(сейчас ×{cur.customer_flow_multiplier})"
        )
    for feature, stage in rules.FEATURE_STAGES.items():
        if stage == target:
            items.append(rules.FEATURE_LABELS[feature])
    if new.max_stores > cur.max_stores:
        chain = rules.CHAIN_UPGRADE
        items.append(
            f"До {new.max_stores} точек; открытие точки — {format_rub(chain.new_store_fee)} "
            f"+ оборотный капитал {format_rub(chain.new_store_working_capital)}"
        )
    if new.daily_rent != cur.daily_rent or new.daily_salary != cur.daily_salary:
        items.append(
            f"Расходы точки в день: аренда {format_rub(new.daily_rent)}, "
            f"зарплата {format_rub(new.daily_salary)}"
        )
    return items


def evaluate_progression(game: Game) -> Progression:
    target = next_stage_of(game.stage)
    stage_label = Stage(game.stage).label
    if target is None:
        return Progression(game.stage, stage_label, None, None)

    if target == Stage.SHOP:
        rule = rules.SHOP_UPGRADE
        store = Store.objects.filter(game=game).order_by("id").first()
        cash = store.cash_balance if store else ZERO
        requirements = [
            _cash_requirement(cash, rule.min_cash, "Касса точки"),
            _days_requirement(days_played(game), rule.min_days),
        ]
        cost = rule.fee
    else:
        rule = rules.CHAIN_UPGRADE
        requirements = [
            _cash_requirement(_total_cash(game), rule.min_cash, "Касса"),
            _profit_requirement(game, rule.profit_window_days),
        ]
        cost = ZERO  # плата за новую точку — при её открытии (фаза 7)

    return Progression(
        stage=game.stage,
        stage_label=stage_label,
        next_stage=target,
        next_stage_label=Stage(target).label,
        requirements=requirements,
        upgrade_cost=cost,
        unlocks=_unlocks(game.stage, target),
    )


# --- Апгрейд -------------------------------------------------------------------------------


def upgrade_stage() -> UpgradeResult:
    """Перейти на следующий этап. Без выполненных условий — 409, ничего не меняется."""
    with transaction.atomic():
        game = lock_game_for_action()
        progression = evaluate_progression(game)
        if progression.is_max:
            raise MaxStageReached(f"Этап «{progression.stage_label}» — последний")
        unmet = [r for r in progression.requirements if not r.met]
        if unmet:
            raise StageRequirementsNotMet(
                f"Нельзя перейти на этап «{progression.next_stage_label}»: "
                + "; ".join(f"{r.label.lower()} — {r.hint}" for r in unmet),
                details={
                    "target_stage": progression.next_stage,
                    "unmet": [
                        {
                            "code": r.code,
                            "label": r.label,
                            "current": r.current,
                            "required": r.required,
                            "hint": r.hint,
                        }
                        for r in unmet
                    ],
                },
            )

        from_stage, to_stage = game.stage, progression.next_stage
        cash_before = _total_cash(game)
        operations: list[Operation] = []
        if to_stage == Stage.SHOP:
            operations.append(_expand_kiosk_to_shop(game, progression.upgrade_cost))

        game.stage = to_stage
        game.save(update_fields=["stage"])
        cash_after = _total_cash(game)
        message = (
            f"Ларёк расширен до магазина: {format_rub(-progression.upgrade_cost)} (инвестиция)"
            if to_stage == Stage.SHOP
            else "Открыт этап «Сеть»: теперь можно открывать новые точки"
        )
        return UpgradeResult(
            game, from_stage, to_stage, operations, cash_before, cash_after, message
        )


def _expand_kiosk_to_shop(game: Game, fee: Decimal) -> Operation:
    store = Store.objects.select_for_update().filter(game=game).order_by("id").first()
    operation = post_operation(
        store=store,
        op_type=OperationType.UPGRADE,
        amount=-fee,
        game_day=game.current_day,
        triggered_by=TriggeredBy.MANUAL,
        comment="Расширение: ларёк → магазин",
    )
    params = rules.STAGE_PARAMS[Stage.SHOP]
    store.refresh_from_db(fields=["cash_balance"])
    store.kind = StoreKind.SHOP
    if store.name == rules.STARTING_STORE_NAME:
        store.name = rules.SHOP_STORE_NAME
    store.daily_rent = params.daily_rent
    store.daily_salary = params.daily_salary
    store.save(update_fields=["kind", "name", "daily_rent", "daily_salary"])
    # Полки только растут (вместимость SHOP > KIOSK), остаток при этом не меняется.
    StoreProduct.objects.filter(store=store, capacity__lt=params.capacity_per_product).update(
        capacity=params.capacity_per_product
    )
    return operation


# --- Функции по этапам -----------------------------------------------------------------------


def feature_states(game: Game) -> list[FeatureState]:
    return [
        FeatureState(
            code=feature,
            label=rules.FEATURE_LABELS[feature],
            available=is_stage_reached(game, stage),
            available_from_stage=stage,
            available_from_label=Stage(stage).label,
        )
        for feature, stage in rules.FEATURE_STAGES.items()
    ]


def require_feature(game: Game, feature: str) -> None:
    """Вызывать в начале сервиса функции, открывающейся с этапа (автоправила, сеть)."""
    stage = rules.FEATURE_STAGES[feature]
    if not is_stage_reached(game, stage):
        raise FeatureLocked(
            f"{rules.FEATURE_LABELS[feature]} откроются на этапе «{Stage(stage).label}»",
            details={"feature": feature, "required_stage": stage, "current_stage": game.stage},
        )


# --- Сеть: открытие новой точки ----------------------------------------------------------------


@dataclass(frozen=True)
class NetworkInfo:
    available: bool  # этап «Сеть» открыт
    stores_count: int
    max_stores: int
    new_store_fee: Decimal  # UPGRADE с текущей точки
    working_capital: Decimal  # стартовые деньги новой точки (CASH_TRANSFER)


@dataclass(frozen=True)
class OpenStoreResult:
    store: Store
    operations: list[Operation]
    message: str


def network_info(game: Game) -> NetworkInfo:
    return NetworkInfo(
        available=is_stage_reached(game, Stage.CHAIN),
        stores_count=Store.objects.filter(game=game).count(),
        max_stores=rules.STAGE_PARAMS[game.stage].max_stores,
        new_store_fee=rules.CHAIN_UPGRADE.new_store_fee,
        working_capital=rules.CHAIN_UPGRADE.new_store_working_capital,
    )


def open_store(*, source_store_id: int) -> OpenStoreResult:
    """Новая точка сети: плата UPGRADE с текущей точки + стартовые деньги парой CASH_TRANSFER.

    Новая точка — магазин с пустыми полками; товар — через «Добавить товар» и заявки.
    Денег «из воздуха» нет: всё, что получает новая точка, списано с текущей.
    """
    with transaction.atomic():
        game = lock_game_for_action()
        require_feature(game, "MULTI_STORE")
        source = get_store(game, source_store_id, for_update=True)
        count = Store.objects.filter(game=game).count()
        limit = rules.STAGE_PARAMS[game.stage].max_stores
        if count >= limit:
            raise StoreLimitReached(
                f"В сети уже {count} точек — это предел", details={"max": limit}
            )
        fee = rules.CHAIN_UPGRADE.new_store_fee
        capital = rules.CHAIN_UPGRADE.new_store_working_capital
        if source.cash_balance < fee + capital:
            raise InsufficientFunds(
                f"Для открытия точки нужно {format_rub(fee + capital)} (плата {format_rub(fee)} + "
                f"стартовые деньги {format_rub(capital)}), в кассе «{source.name}» "
                f"{format_rub(source.cash_balance)}",
                details={"required": str(fee + capital), "available": str(source.cash_balance)},
            )

        params = rules.STAGE_PARAMS[Stage.CHAIN]
        store = Store.objects.create(
            game=game,
            name=f"Магазин №{count + 1}",
            kind=StoreKind.SHOP,
            opened_on_day=game.current_day,
            daily_rent=params.daily_rent,
            daily_salary=params.daily_salary,
        )
        day, group = game.current_day, uuid.uuid4()
        operations = [
            post_operation(
                store=source,
                op_type=OperationType.UPGRADE,
                amount=-fee,
                game_day=day,
                triggered_by=TriggeredBy.MANUAL,
                comment=f"Открытие точки «{store.name}»",
            ),
            post_operation(
                store=source,
                op_type=OperationType.CASH_TRANSFER_OUT,
                amount=-capital,
                game_day=day,
                triggered_by=TriggeredBy.MANUAL,
                transfer_group=group,
                comment=f"Стартовые деньги для «{store.name}»",
            ),
            post_operation(
                store=store,
                op_type=OperationType.CASH_TRANSFER_IN,
                amount=capital,
                game_day=day,
                triggered_by=TriggeredBy.MANUAL,
                transfer_group=group,
                comment=f"Стартовые деньги от «{source.name}»",
            ),
        ]
        return OpenStoreResult(
            store=store,
            operations=operations,
            message=(
                f"Открыта точка «{store.name}»: плата {format_rub(fee)} (инвестиция), "
                f"стартовые деньги {format_rub(capital)} переведены из «{source.name}»"
            ),
        )
