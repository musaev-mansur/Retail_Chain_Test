from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction

from apps.common.errors import ImmutableRecordError
from apps.forecasting.models import AdaptationKind, AdaptationLog, DemandForecast

pytestmark = pytest.mark.django_db


def assert_db_rejects(fn, constraint: str) -> None:
    with pytest.raises(IntegrityError, match=constraint), transaction.atomic():
        fn()


@pytest.fixture
def forecast(store, product):
    return DemandForecast.objects.create(
        store=store, product=product, forecast=Decimal("10"), alpha=Decimal("0.3")
    )


@pytest.mark.parametrize("alpha", [Decimal("0"), Decimal("1.001")])
def test_alpha_must_be_in_0_1(forecast, alpha):
    assert_db_rejects(
        lambda: DemandForecast.objects.filter(pk=forecast.pk).update(alpha=alpha),
        "forecast_alpha_in_0_1",
    )


def test_forecast_cannot_be_negative(forecast):
    assert_db_rejects(
        lambda: DemandForecast.objects.filter(pk=forecast.pk).update(forecast=Decimal("-1")),
        "forecast_value_gte_0",
    )


def test_update_log_requires_observation(forecast):
    assert_db_rejects(
        lambda: AdaptationLog.objects.create(
            forecast=forecast,
            game_day=1,
            kind=AdaptationKind.UPDATE,
            old_forecast=Decimal("10"),
            new_forecast=Decimal("11"),
            alpha=Decimal("0.3"),
        ),
        "adaptationlog_update_has_observation",
    )


def test_adaptation_log_is_append_only(forecast):
    log = AdaptationLog.objects.create(
        forecast=forecast,
        game_day=1,
        kind=AdaptationKind.RESET,
        old_forecast=Decimal("12"),
        new_forecast=Decimal("10"),
        alpha=Decimal("0.3"),
    )
    with pytest.raises(ImmutableRecordError):
        log.save()
    with pytest.raises(ImmutableRecordError):
        AdaptationLog.objects.all().delete()
