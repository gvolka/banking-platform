from ledgerly_common.settings import *

SERVICE_NAME = "core"
INSTALLED_APPS = [*COMMON_APPS, "ledger"]
GAUGES = ["ledger.gauges.collect"]
SPECTACULAR_SETTINGS |= {"TITLE": "Ledgerly Core Banking API"}
