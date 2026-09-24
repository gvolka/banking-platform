"""Settings every service starts from. A service's own settings.py imports * from here."""

from datetime import timedelta
from pathlib import Path

import environ

env = environ.Env()


def secret(name, **options):
    """Read NAME, or the file that NAME_FILE points to, which is how secrets get mounted."""
    path = env.str(f"{name}_FILE", default="")
    return Path(path).read_text().strip() if path else env.str(name, **options)


DEBUG = env.bool("DJANGO_DEBUG", default=False)
# No default on purpose: a service must refuse to start without a real secret.
SECRET_KEY = secret("DJANGO_SECRET_KEY")
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

COMMON_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "rest_framework",
    "drf_spectacular",
    "ledgerly_common.outbox",
    "ledgerly_common.audit",
    "ledgerly_common.tracing",
]

MIDDLEWARE = [
    "ledgerly_common.metrics.MetricsMiddleware",
    "ledgerly_common.logs.RequestLogMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": []},
    }
]

DATABASES = {"default": env.db("DATABASE_URL")}
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Shared by the services so they can recognise each other. Never leaves the private network.
INTERNAL_SERVICE_SECRET = secret("INTERNAL_SERVICE_SECRET")

SIMPLE_JWT = {
    "ALGORITHM": "RS256",
    "VERIFYING_KEY": secret("JWT_PUBLIC_KEY"),
    "SIGNING_KEY": None,  # only Identity sets this
    "ISSUER": "ledgerly-identity",
    "AUDIENCE": "ledgerly",
    "USER_ID_CLAIM": "sub",
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "TOKEN_USER_CLASS": "ledgerly_common.user_auth.Principal",
}

KAFKA_SERVERS = env.str("KAFKA_SERVERS", default="localhost:19092")
# SSL anywhere the brokers aren't on the same machine
KAFKA_SECURITY_PROTOCOL = env.str("KAFKA_SECURITY_PROTOCOL", default="PLAINTEXT")
EVENTS_TOPIC = env.str("EVENTS_TOPIC", default="ledgerly.events.v1")

EMAIL_HOST = env.str("EMAIL_HOST", default="localhost")
EMAIL_PORT = env.int("EMAIL_PORT", default=1025)
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=False)
EMAIL_HOST_USER = env.str("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = secret("EMAIL_HOST_PASSWORD", default="")
EMAIL_TIMEOUT = 5
DEFAULT_FROM_EMAIL = "Ledgerly <no-reply@ledgerly.test>"
WEB_URL = env.str("WEB_URL", default="http://localhost:8080")

LANGUAGE_CODE = "en-gb"
TIME_ZONE = "UTC"
USE_TZ = True
STATIC_URL = "static/"

# Functions that report a service's own numbers, see ledgerly_common.metrics
GAUGES = []

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"json": {"()": "ledgerly_common.logs.JsonFormatter"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "json"}},
    "root": {"handlers": ["console"], "level": env.str("LOG_LEVEL", default="INFO")},
    "loggers": {
        # Our own request log says the same with more detail
        "django.request": {"level": "ERROR"},
        "django": {"handlers": [], "propagate": True},
    },
}

SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

REDIS_URL = env.str("REDIS_URL", default="")
if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
            "KEY_PREFIX": env.str("SERVICE_NAME", default="ledgerly"),
        }
    }

# Raised only by the load test, which sends a year of one customer's payments in a minute
THROTTLE_SCALE = env.int("THROTTLE_SCALE", default=1)

REST_FRAMEWORK = {
    # Closed by default: a view has to opt out of authentication, never in to it.
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTStatelessUserAuthentication"
    ],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "ledgerly_common.errors.exception_handler",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": f"{60 * THROTTLE_SCALE}/min",
        "user": f"{300 * THROTTLE_SCALE}/min",
        "login_ip": f"{20 * THROTTLE_SCALE}/min",
        "login_email": f"{10 * THROTTLE_SCALE}/min",
    },
    # The gateway replaces X-Forwarded-For, so the last address in it is the real client
    "NUM_PROXIES": 1,
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
    "UNAUTHENTICATED_USER": None,
}

SPECTACULAR_SETTINGS = {
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SERVE_PERMISSIONS": ["rest_framework.permissions.AllowAny"],
    "SERVE_AUTHENTICATION": [],
}
