"""Базовые классы моделей.

AppendOnlyModel — журнал «только добавление»: запись можно создать, но нельзя изменить или удалить
ни через экземпляр, ни через QuerySet. Для денежных таблиц дополнительно стоит триггер PostgreSQL
(см. ledger/migrations/*_append_only_triggers.py) — он ловит сырой SQL и обход ORM.
"""

from typing import Any, NoReturn

from django.db import models

from apps.common.errors import ImmutableRecordError


def _forbid(model: type[models.Model], action: str) -> NoReturn:
    raise ImmutableRecordError(
        f"Записи «{model._meta.verbose_name}» нельзя {action}: журнал только для добавления",
        details={"model": model._meta.label, "action": action},
    )


class AppendOnlyQuerySet(models.QuerySet):
    def update(self, **kwargs: Any) -> NoReturn:
        _forbid(self.model, "изменять")

    def bulk_update(self, objs: Any, fields: Any, batch_size: int | None = None) -> NoReturn:
        _forbid(self.model, "изменять")

    def delete(self) -> NoReturn:
        _forbid(self.model, "удалять")

    # Используется Collector'ом Django для «быстрого» удаления в обход delete().
    def _raw_delete(self, using: Any) -> NoReturn:
        _forbid(self.model, "удалять")


class AppendOnlyManager(models.Manager.from_queryset(AppendOnlyQuerySet)):
    pass


class AppendOnlyModel(models.Model):
    objects = AppendOnlyManager()

    class Meta:
        abstract = True

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            _forbid(type(self), "изменять")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> NoReturn:
        _forbid(type(self), "удалять")
