from ledgerly_common.settings import *

SERVICE_NAME = "notifications"
INSTALLED_APPS = [*COMMON_APPS, "notify"]
FIELD_ENCRYPTION_KEYS = secret("FIELD_ENCRYPTION_KEYS").split(",")
DEAD_LETTER_TOPIC = env.str("DEAD_LETTER_TOPIC", default="ledgerly.notifications.dead.v1")
