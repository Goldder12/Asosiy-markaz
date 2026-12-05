"""`DATABASE_URL` → Django `DATABASES['default']` (tashqi kutubxonasiz, Django'siz sinaladi).

    postgresql://foydalanuvchi:parol@host:5432/baza?sslmode=require
    sqlite:///db.sqlite3          (nisbiy yo'l — loyiha ildiziga nisbatan)
    sqlite:////abs/yo'l/db.sqlite3 (mutlaq yo'l)

Parol ichidagi maxsus belgilar URL-kodlanadi (`@` → `%40`).
"""

from __future__ import annotations

from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

POSTGRES_SCHEMES = ("postgres", "postgresql", "pgsql")
POSTGRES_ENGINE = "django.db.backends.postgresql"
SQLITE_ENGINE = "django.db.backends.sqlite3"
ALLOWED_OPTIONS = ("sslmode", "connect_timeout")


def parse_database_url(url: str, base_dir: Path) -> dict:
    parsed = urlparse(url.strip())
    scheme = parsed.scheme.lower()
    if scheme in POSTGRES_SCHEMES:
        return _postgres(parsed)
    if scheme == "sqlite":
        return _sqlite(parsed, base_dir)
    raise ValueError(
        f"DATABASE_URL sxemasi qo'llab-quvvatlanmaydi: {parsed.scheme!r} (postgresql yoki sqlite)"
    )


def _postgres(parsed) -> dict:
    name = unquote(parsed.path.lstrip("/"))
    if not name:
        raise ValueError("DATABASE_URL da baza nomi yo'q (postgresql://u:p@host:5432/BAZA).")
    config = {
        "ENGINE": POSTGRES_ENGINE,
        "NAME": name,
        "USER": unquote(parsed.username or ""),
        "PASSWORD": unquote(parsed.password or ""),
        "HOST": parsed.hostname or "",
        "PORT": str(parsed.port or ""),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
    }
    options = {}
    for key, values in parse_qs(parsed.query).items():
        if key not in ALLOWED_OPTIONS:
            raise ValueError(f"DATABASE_URL da ruxsat etilmagan parametr: {key}")
        value = values[-1]
        options[key] = int(value) if key == "connect_timeout" else value
    if options:
        config["OPTIONS"] = options
    return config


def _sqlite(parsed, base_dir: Path) -> dict:
    raw = unquote(parsed.path)[1:]  # sqlite:///x.db → 'x.db'; sqlite:////abs/x.db → '/abs/x.db'
    if not raw:
        raise ValueError("DATABASE_URL da fayl yo'li yo'q (sqlite:///db.sqlite3).")
    path = Path(raw)
    return {"ENGINE": SQLITE_ENGINE, "NAME": path if path.is_absolute() else base_dir / path}
