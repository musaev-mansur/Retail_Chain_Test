"""Admin зарегистрирован для всех моделей проекта, с поиском и фильтрами; страницы открываются."""

import pytest
from django.apps import apps
from django.contrib import admin

PROJECT_APPS = ("game", "catalog", "stores", "ledger", "procurement", "automation", "forecasting")
PROJECT_MODELS = [
    model for label in PROJECT_APPS for model in apps.get_app_config(label).get_models()
]


@pytest.mark.parametrize("model", PROJECT_MODELS, ids=lambda m: m._meta.label)
def test_model_registered_with_search_and_filters(model):
    model_admin = admin.site._registry.get(model)

    assert model_admin is not None, f"{model._meta.label} не зарегистрирована в admin"
    assert model_admin.search_fields, f"{model._meta.label}: нет search_fields"
    assert model_admin.list_filter, f"{model._meta.label}: нет list_filter"


@pytest.mark.django_db
@pytest.mark.parametrize("model", PROJECT_MODELS, ids=lambda m: m._meta.label)
def test_changelist_with_search_opens(admin_client, model):
    url = f"/admin/{model._meta.app_label}/{model._meta.model_name}/?q=тест"

    assert admin_client.get(url).status_code == 200
