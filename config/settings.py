"""Amlak project settings (phase 3: logging, session/cookie settings, SMS and middleware added)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "local-development-only-change-me")
DEBUG = os.getenv("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = [h for h in os.getenv("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if h]

# وب اپلیکیشن‌های پروژه
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "accounts",
    "properties",
    "inquiries",
    "core",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.middleware.RequestLogMiddleware",  # ثبت هر درخواست در لاگ
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
        "core.context_processors.compare_counter",  # تعداد ملک‌های لیست مقایسه برای نوار بالا
    ]},
}]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# پایگاه‌داده PostgreSQL
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("POSTGRES_DB", "amlak"),
        "USER": os.getenv("POSTGRES_USER", "amlak"),
        "PASSWORD": os.getenv("POSTGRES_PASSWORD", "amlak"),
        "HOST": os.getenv("POSTGRES_HOST", "127.0.0.1"),
        "PORT": os.getenv("POSTGRES_PORT", "5432"),
    }
}

AUTH_USER_MODEL = "accounts.User"

LANGUAGE_CODE = "fa"
TIME_ZONE = "Asia/Tehran"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ورود و خروج کاربران
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "home"

# ایمیل اطلاع‌رسانی پاسخ مشاور: در توسعه، متن ایمیل در لاگ داکر چاپ می‌شود
EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = "Amlak <no-reply@example.com>"

# پیامک اطلاع‌رسانی: در حالت پیش‌فرض (console) متن پیامک فقط در لاگ نوشته می‌شود
SMS_PROVIDER = os.getenv("SMS_PROVIDER", "console")  # console | twilio
SMS_ACCOUNT_SID = os.getenv("SMS_ACCOUNT_SID", "")
SMS_AUTH_TOKEN = os.getenv("SMS_AUTH_TOKEN", "")
SMS_FROM_NUMBER = os.getenv("SMS_FROM_NUMBER", "")

# مدیریت session و cookie
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14  # ورود با «مرا به خاطر بسپار»: ۱۴ روز
SESSION_COOKIE_HTTPONLY = True  # جاوااسکریپت صفحه به کوکی session دسترسی ندارد
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = not DEBUG  # در حالت production فقط روی HTTPS
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = not DEBUG
LAST_SEARCH_COOKIE = "last_search"  # کوکی آخرین جست‌وجوی کاربر
LAST_SEARCH_COOKIE_AGE = 60 * 60 * 24 * 30  # ۳۰ روز

# لاگ: هم روی کنسول (docker compose logs web) و هم داخل فایل logs/amlak.log
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)
LOG_LEVEL = os.getenv("DJANGO_LOG_LEVEL", "INFO")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {"format": "{asctime} {levelname:<7} {name} | {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "standard"},
        "file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": LOG_DIR / "amlak.log",
            "maxBytes": 1_000_000,
            "backupCount": 3,
            "encoding": "utf-8",
            "formatter": "standard",
        },
    },
    # هر اپ یک logger هم‌نام خودش دارد (logging.getLogger(__name__) در فایل‌های آن اپ)
    "loggers": {
        name: {"handlers": ["console", "file"], "level": LOG_LEVEL, "propagate": False}
        for name in ("accounts", "properties", "inquiries", "core")
    },
    "root": {"handlers": ["console"], "level": "WARNING"},
}
