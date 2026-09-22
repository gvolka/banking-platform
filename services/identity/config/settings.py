from ledgerly_common.settings import *

SERVICE_NAME = "identity"
INSTALLED_APPS = [
    *COMMON_APPS,
    "rest_framework_simplejwt.token_blacklist",
    "django_otp",
    "django_otp.plugins.otp_totp",
    "django_otp.plugins.otp_static",
    "users",
    "kyc",
]
SPECTACULAR_SETTINGS |= {"TITLE": "Ledgerly Identity API"}

SIMPLE_JWT |= {"SIGNING_KEY": secret("JWT_PRIVATE_KEY")}

OTP_TOTP_ISSUER = "Ledgerly"

FIELD_ENCRYPTION_KEYS = secret("FIELD_ENCRYPTION_KEYS").split(",")

AUTH_USER_MODEL = "users.User"
PASSWORD_RESET_TIMEOUT = 60 * 60
PASSWORD_HASHERS = ["django.contrib.auth.hashers.Argon2PasswordHasher"]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{name}", "OPTIONS": options}
    for name, options in [
        ("UserAttributeSimilarityValidator", {"user_attributes": ["email"]}),
        ("MinimumLengthValidator", {"min_length": 12}),
        ("CommonPasswordValidator", {}),
        ("NumericPasswordValidator", {}),
    ]
]

EXPORT_FROM = {
    "core": env.str("CORE_URL", default="http://localhost:8101"),
    "payments": env.str("PAYMENTS_URL", default="http://localhost:8103"),
}

# Allows the demo logins, whose passwords are public. Only ever for a sandbox.
DEMO = env.bool("DEMO", default=False)
GATEWAY_URL = env.str("GATEWAY_URL", default="http://localhost:8080")
