from ledgerly_common.settings import *

SERVICE_NAME = "payments"
INSTALLED_APPS = [*COMMON_APPS, "payments"]
SPECTACULAR_SETTINGS |= {"TITLE": "Ledgerly Payments API"}

CORE_URL = env.str("CORE_URL", default="http://localhost:8001")
IDENTITY_URL = env.str("IDENTITY_URL", default="http://localhost:8002")

DAILY_LIMIT_MINOR = env.int("DAILY_LIMIT_MINOR", default=20_000_00)
REVIEW_AMOUNT_MINOR = env.int("REVIEW_AMOUNT_MINOR", default=5_000_00)
REVIEW_PAYMENTS_IN_10_MIN = env.int("REVIEW_PAYMENTS_IN_10_MIN", default=5)
