"""Nom → klass ro'yxatlari (OCP): yangi eksport/import/format = yangi klass.

Yangi modul `exporters/` yoki `importers/` papkasiga qo'yilsa, `load_plugins()` uni avtomatik
import qiladi va dekorator o'zini ro'yxatga oladi — boshqa fayllar o'zgarmaydi.
"""

from __future__ import annotations

import importlib
import pkgutil
import threading
from collections.abc import Iterator
from typing import Generic, TypeVar

T = TypeVar("T")


class Registry(Generic[T]):
    def __init__(self, kind: str):
        self.kind = kind
        self._items: dict[str, type[T]] = {}

    def register(self, name: str):
        def decorator(cls: type[T]) -> type[T]:
            existing = self._items.get(name)
            if existing is not None and existing is not cls:
                raise ValueError(f"{self.kind} «{name}» allaqachon ro'yxatga olingan: {existing}")
            self._items[name] = cls
            return cls

        return decorator

    def get(self, name: str) -> type[T] | None:
        load_plugins()
        return self._items.get(name)

    def items(self) -> Iterator[tuple[str, type[T]]]:
        load_plugins()
        return iter(sorted(self._items.items()))

    def names(self) -> list[str]:
        load_plugins()
        return sorted(self._items)


datasets: Registry = Registry("Dataset")
formats: Registry = Registry("Format")
importers: Registry = Registry("Importer")

register_dataset = datasets.register
register_format = formats.register
register_importer = importers.register

_PACKAGES = ("apps.exchange.exporters", "apps.exchange.importers")
_loaded = False
_lock = threading.Lock()


def load_plugins() -> None:
    """`exporters` va `importers` paketlaridagi barcha modullarni bir marta import qiladi."""
    global _loaded
    if _loaded:
        return
    with _lock:
        if _loaded:
            return
        for package_name in _PACKAGES:
            package = importlib.import_module(package_name)
            for module in pkgutil.iter_modules(package.__path__):
                importlib.import_module(f"{package_name}.{module.name}")
        _loaded = True
