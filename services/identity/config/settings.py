from ledgerly_common.settings import *

SERVICE_NAME = "identity"
INSTALLED_APPS = [*COMMON_APPS, "rest_framework_simplejwt.token_blacklist", "users"]
SPECTACULAR_SETTINGS |= {"TITLE": "Ledgerly Identity API"}

SIMPLE_JWT |= {"SIGNING_KEY": secret("JWT_PRIVATE_KEY")}

AUTH_USER_MODEL = "users.User"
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
