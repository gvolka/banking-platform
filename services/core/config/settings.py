from ledgerly_common.settings import *

SERVICE_NAME = "core"
INSTALLED_APPS = [*COMMON_APPS, "ledger"]
SPECTACULAR_SETTINGS |= {"TITLE": "Ledgerly Core Banking API"}
