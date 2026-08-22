from ledgerly_common.settings import *

SERVICE_NAME = "payments"
INSTALLED_APPS = [*COMMON_APPS, "payments"]
SPECTACULAR_SETTINGS |= {"TITLE": "Ledgerly Payments API"}

CORE_URL = env.str("CORE_URL", default="http://localhost:8001")
IDENTITY_URL = env.str("IDENTITY_URL", default="http://localhost:8002")
