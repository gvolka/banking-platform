from ledgerly_common.settings import *

SERVICE_NAME = "payments"
INSTALLED_APPS = [*COMMON_APPS, "payments"]
GAUGES = ["payments.gauges.collect"]
SPECTACULAR_SETTINGS |= {"TITLE": "Ledgerly Payments API"}

CORE_URL = env.str("CORE_URL", default="http://localhost:8101")
IDENTITY_URL = env.str("IDENTITY_URL", default="http://localhost:8102")

DAILY_LIMIT_MINOR = env.int("DAILY_LIMIT_MINOR", default=20_000_00)
REVIEW_AMOUNT_MINOR = env.int("REVIEW_AMOUNT_MINOR", default=5_000_00)
REVIEW_PAYMENTS_IN_10_MIN = env.int("REVIEW_PAYMENTS_IN_10_MIN", default=5)

# At or above this, the customer has to have typed a one-time code in the last few minutes
STEP_UP_AMOUNT_MINOR = env.int("STEP_UP_AMOUNT_MINOR", default=500_00)
STEP_UP_LASTS_SECONDS = 5 * 60

# Without a key, a stand-in takes Stripe's place. A live key is refused.
STRIPE_SECRET_KEY = secret("STRIPE_SECRET_KEY", default="")
STRIPE_WEBHOOK_SECRET = secret("STRIPE_WEBHOOK_SECRET")
