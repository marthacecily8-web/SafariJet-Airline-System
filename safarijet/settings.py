"""SafariJet settings."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env_bool(name, default=False):
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name, default=""):
    return [x.strip() for x in os.getenv(name, default).split(",") if x.strip()]


SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-insecure-key-change-me")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = ["DJANGO_ALLOWED_HOSTS", "localhost","127.0.0.1"]
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS","")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework.authtoken",
    "drf_spectacular",
    "accounts",
    "flights",
    "bookings",
    "payments",
    "api",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "safarijet.urls"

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

WSGI_APPLICATION = "safarijet.wsgi.application"
ASGI_APPLICATION = "safarijet.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Nairobi"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "bookings:my_bookings"
LOGOUT_REDIRECT_URL = "flights:home"

# ---------------------------------------------------------------- REST API
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
        "rest_framework.authentication.TokenAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticatedOrReadOnly"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 12,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {"anon": "120/min", "user": "300/min"},
}

SPECTACULAR_SETTINGS = {
    "TITLE": "SafariJet API",
    "DESCRIPTION": (
        "REST API for **SafariJet** - search flights, book seats and pay with **M-Pesa**.\n\n"
        "### Authentication\n"
        "Create an account at `POST /api/auth/register/` (or log in at `POST /api/auth/token/`) "
        "to receive a token, then send it as `Authorization: Token <your-token>`.\n\n"
        "### Typical flow\n"
        "1. `GET /api/flights/` to search\n"
        "2. `POST /api/bookings/` to reserve seats\n"
        "3. `POST /api/payments/mpesa/stk-push/` to trigger the M-Pesa prompt on the customer's phone\n"
        "4. Poll `GET /api/payments/{id}/status/` until it is `SUCCESS`"
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "TAGS": [
        {"name": "Auth", "description": "Registration and tokens"},
        {"name": "Airports", "description": "Airports we fly to"},
        {"name": "Flights", "description": "Search and view flights"},
        {"name": "Bookings", "description": "Create, view and cancel bookings"},
        {"name": "Payments", "description": "M-Pesa STK Push payments"},
    ],
}

# ------------------------------------------------------------------ M-Pesa
MPESA = {
    "SIMULATE": env_bool("MPESA_SIMULATE", False),  # If True, no actual M-Pesa requests are made
    "ENV": os.getenv("MPESA_ENV", "sandbox"),  # sandbox | production
    "CONSUMER_KEY": os.getenv("MPESA_CONSUMER_KEY", ""),
    "CONSUMER_SECRET": os.getenv("MPESA_CONSUMER_SECRET", ""),
    "SHORTCODE": os.getenv("MPESA_SHORTCODE", "174379"),
    "PASSKEY": os.getenv("MPESA_PASSKEY", ""),
    "TRANSACTION_TYPE": os.getenv("MPESA_TRANSACTION_TYPE", "CustomerPayBillOnline"),
    "CALLBACK_BASE_URL": os.getenv("MPESA_CALLBACK_BASE_URL", "http://localhost:8000").rstrip("/"),
    "CALLBACK_SECRET": os.getenv("MPESA_CALLBACK_SECRET", "dev-callback-secret"),
}

# Seats are released if a booking is not paid within this many minutes
BOOKING_PAYMENT_WINDOW_MINUTES = 30

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
