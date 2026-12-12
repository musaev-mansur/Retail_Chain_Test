# Тесты идут на PostgreSQL (не SQLite): нужны CHECK-ограничения, триггеры и select_for_update.
from .base import *

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
