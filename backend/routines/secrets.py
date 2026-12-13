"""Almacén de claves de la app (una instancia, en la carpeta de datos)."""
from __future__ import annotations

from functools import lru_cache

from django.conf import settings

from engine.secret_store import SecretStore


@lru_cache(maxsize=1)
def secret_store() -> SecretStore:
    return SecretStore(settings.DATA_DIR)
