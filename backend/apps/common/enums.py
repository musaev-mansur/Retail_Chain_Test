"""Перечисления, общие для нескольких приложений (чтобы приложения не импортировали друг друга)."""

from django.db import models


class Stage(models.TextChoices):
    KIOSK = "KIOSK", "Ларёк"
    SHOP = "SHOP", "Магазин"
    CHAIN = "CHAIN", "Сеть"


class TriggeredBy(models.TextChoices):
    MANUAL = "MANUAL", "Вручную"
    RULE = "RULE", "Автоправило"
    SIMULATION = "SIMULATION", "Симуляция"
    SYSTEM = "SYSTEM", "Система"
