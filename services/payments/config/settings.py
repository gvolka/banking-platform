from ledgerly_common.settings import *

SERVICE_NAME = "payments"
INSTALLED_APPS = [*COMMON_APPS, "payments"]
SPECTACULAR_SETTINGS |= {"TITLE": "Ledgerly Payments API"}
