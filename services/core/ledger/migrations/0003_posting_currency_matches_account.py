from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("ledger", "0002_journal_and_postings")]

    operations = [
        migrations.RunSQL(
            sql="""
                ALTER TABLE ledger_posting
                ADD CONSTRAINT posting_currency_matches_account
                FOREIGN KEY (account_id, currency) REFERENCES ledger_account (id, currency);
            """,
            reverse_sql="""
                ALTER TABLE ledger_posting DROP CONSTRAINT posting_currency_matches_account;
            """,
        )
    ]
