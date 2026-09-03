from django.db import migrations

from ledgerly_common.append_only import append_only


class Migration(migrations.Migration):
    dependencies = [("audit", "0001_audit")]

    operations = [append_only("audit_auditentry")]
