"""Production sozlamalari (SEC-01, SEC-06, BUG-12, DB-05, OPS-07)."""

import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403

DEBUG = False

if not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS:  # noqa: F405
    raise ImproperlyConfigured(
        "Production uchun ALLOWED_HOSTS aniq domen(lar) bilan berilishi kerak ('*' mumkin emas)."
    )
if len(SECRET_KEY) < 50:  # noqa: F405
    raise ImproperlyConfigured("Production uchun SECRET_KEY kamida 50 belgidan iborat bo'lsin.")

# --- Baza: faqat PostgreSQL (DB-05) ------------------------------------------------
_ENGINE = DATABASES["default"]["ENGINE"]  # noqa: F405
if not DATABASE_URL or _ENGINE != "django.db.backends.postgresql":  # noqa: F405
    raise ImproperlyConfigured(
        "Production uchun DATABASE_URL (postgresql://...) majburiy: SQLite ishlatilmaydi."
    )

# --- Statik fayllar: whitenoise (BUG-12) ----------------------------------------
# Manifest (hash) saqlash ataylab ishlatilmaydi: vendor CSS (fontawesome .ttf, bootstrap .map)
# lokal nusxada yo'q fayllarga ishora qiladi va `collectstatic` ni yiqitar edi.
MIDDLEWARE = list(MIDDLEWARE)  # noqa: F405
MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

# --- HTTPS va cookie'lar --------------------------------------------------------
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)  # noqa: F405
SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", 31536000))
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"

# nginx/proxy orqasida ishlaganda (HTTPS ni proxy tugatadi) yoqing
if env_bool("BEHIND_PROXY", False):  # noqa: F405
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")  # noqa: F405
# Proxy/Docker healthcheck HTTP orqali ham ishlashi uchun (faqat shu yo'l).
SECURE_REDIRECT_EXEMPT = [r"^healthz/$"]

# --- Jurnal fayli ---------------------------------------------------------------
LOG_DIR.mkdir(exist_ok=True)  # noqa: F405
LOGGING["handlers"]["file"] = {  # noqa: F405
    "class": "logging.handlers.RotatingFileHandler",
    "filename": LOG_DIR / "app.log",  # noqa: F405
    "maxBytes": 5 * 1024 * 1024,
    "backupCount": 5,
    "encoding": "utf-8",
    "formatter": "verbose",
}
LOGGING["root"]["handlers"].append("file")  # noqa: F405
LOGGING["loggers"]["django"]["handlers"].append("file")  # noqa: F405
LOGGING["loggers"]["apps"]["handlers"].append("file")  # noqa: F405

# --- Xatolar monitoringi (ixtiyoriy, OPS-07): SENTRY_DSN berilsa yoqiladi -----------------
SENTRY_DSN = os.environ.get("SENTRY_DSN", "").strip()
if SENTRY_DSN:
    try:
        import sentry_sdk
    except ImportError as exc:
        raise ImproperlyConfigured(
            "SENTRY_DSN berilgan, lekin sentry-sdk o'rnatilmagan: "
            "pip install -r requirements/monitoring.txt"
        ) from exc
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=os.environ.get("SENTRY_ENVIRONMENT", "production"),
        traces_sample_rate=float(os.environ.get("SENTRY_TRACES_SAMPLE_RATE", 0)),
        send_default_pii=False,  # o'quvchilar (ko'pchiligi voyaga yetmagan) ma'lumoti yuborilmaydi
    )
