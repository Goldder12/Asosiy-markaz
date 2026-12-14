"""Umumiy sozlamalar. Sirlar va muhitga bog'liq qiymatlar `.env` dan olinadi (SEC-01)."""

import os
from pathlib import Path

from django.contrib.messages import constants as message_constants
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

from config.dburl import parse_database_url

BASE_DIR = Path(__file__).resolve().parent.parent.parent

load_dotenv(BASE_DIR / ".env")


def env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


# --- Sirlar (kodda saqlanmaydi) -------------------------------------------------
_PLACEHOLDER_KEY = "bu-yerga-yangi-kalit"
SECRET_KEY = os.environ.get("SECRET_KEY", "").strip()
if not SECRET_KEY or SECRET_KEY == _PLACEHOLDER_KEY:
    raise ImproperlyConfigured(
        "SECRET_KEY o'rnatilmagan. `.env` faylida yangi kalit belgilang. Kalit yaratish:\n"
        '  python -c "from django.core.management.utils import get_random_secret_key; '
        'print(get_random_secret_key())"'
    )

DEBUG = False  # dev.py va prod.py o'zi belgilaydi
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS")

# --- Ilovalar -----------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "apps.core",
    "apps.accounts",
    "apps.students",
    "apps.teachers",
    "apps.courses",
    "apps.billing",
    "apps.reports",
    "apps.exchange",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# --- Baza (DB-05) ----------------------------------------------------------------
# `DATABASE_URL` berilsa — shu (prod'da PostgreSQL majburiy); berilmasa — lokal SQLite (dev).
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
if DATABASE_URL:
    try:
        DATABASES = {"default": parse_database_url(DATABASE_URL, BASE_DIR)}
    except ValueError as exc:
        raise ImproperlyConfigured(str(exc)) from exc
else:
    DATABASES = {
        "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}
    }
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "asosiy-markaz",
    }
}

# --- Parol va autentifikatsiya --------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "core:home"
LOGOUT_REDIRECT_URL = "accounts:login"

# Kirish urinishlarini cheklash (SEC-04): LOGIN_LOCKOUT_SECONDS ichida
# LOGIN_MAX_ATTEMPTS ta muvaffaqiyatsiz urinishdan keyin bloklanadi.
LOGIN_MAX_ATTEMPTS = int(os.environ.get("LOGIN_MAX_ATTEMPTS", 5))
LOGIN_LOCKOUT_SECONDS = int(os.environ.get("LOGIN_LOCKOUT_SECONDS", 300))

# --- Xavfsizlik (umumiy) --------------------------------------------------------
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False  # shablon/JS formalari uchun; sessiya cookie'si HttpOnly

# --- Til va vaqt (BUG-12, BIZ-14) -----------------------------------------------
LANGUAGE_CODE = "uz"
TIME_ZONE = "Asia/Tashkent"
USE_I18N = True
USE_TZ = True

# --- Statik va media (BUG-12) ---------------------------------------------------
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# --- Import/eksport (SEC-08) ----------------------------------------------------
EXCHANGE_MAX_UPLOAD_BYTES = int(os.environ.get("EXCHANGE_MAX_UPLOAD_BYTES", 5 * 1024 * 1024))
EXCHANGE_MAX_ROWS = int(os.environ.get("EXCHANGE_MAX_ROWS", 5000))
EXCHANGE_TMP_DIR = BASE_DIR / "tmp" / "imports"  # oldindan ko'rish va tasdiqlash orasida

# --- Markaz ma'lumotlari (chekda chiqadi) -------------------------------------------------
MARKAZ = {
    "nomi": os.environ.get("MARKAZ_NOMI", "Asosiy markaz"),
    "manzil": os.environ.get("MARKAZ_MANZIL", ""),
    "telefon": os.environ.get("MARKAZ_TELEFON", ""),
}

# --- Xabarlar (Bootstrap alert sinflariga mos) ------------------------------------
MESSAGE_TAGS = {message_constants.ERROR: "danger"}

# --- Jurnal ---------------------------------------------------------------------
LOG_DIR = BASE_DIR / "logs"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{asctime} {levelname} {name} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "verbose"},
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": os.environ.get("DJANGO_LOG_LEVEL", "INFO"),
            "propagate": False,
        },
        "apps": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}
