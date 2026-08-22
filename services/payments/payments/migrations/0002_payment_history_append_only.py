from django.db import migrations
from ledgerly_common.append_only import append_only


class Migration(migrations.Migration):
    dependencies = [("payments", "0001_payments")]

    operations = [append_only("payments_paymentevent")]
