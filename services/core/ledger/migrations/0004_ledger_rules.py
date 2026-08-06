from django.db import migrations
from ledgerly_common.append_only import append_only

# Deferred, so it runs at COMMIT when every posting of the entry is in place. It fires for the
# entry as well as for its postings, which also catches an entry with no postings at all.
ZERO_SUM = """
CREATE FUNCTION check_journal_balances() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    entry uuid := CASE WHEN TG_TABLE_NAME = 'ledger_journalentry'
                       THEN (to_jsonb(NEW) ->> 'id')::uuid
                       ELSE (to_jsonb(NEW) ->> 'journal_id')::uuid END;
BEGIN
    IF (SELECT count(*) FROM ledger_posting WHERE journal_id = entry) < 2 THEN
        RAISE EXCEPTION 'journal entry % has fewer than two postings', entry
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF EXISTS (
        SELECT 1 FROM ledger_posting WHERE journal_id = entry
        GROUP BY currency HAVING sum(amount_minor) <> 0
    ) THEN
        RAISE EXCEPTION 'journal entry % does not sum to zero', entry
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NULL;
END $$;

CREATE CONSTRAINT TRIGGER journal_entry_balances AFTER INSERT ON ledger_journalentry
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION check_journal_balances();
CREATE CONSTRAINT TRIGGER posting_balances AFTER INSERT ON ledger_posting
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION check_journal_balances();
"""


class Migration(migrations.Migration):
    dependencies = [("ledger", "0003_posting_currency_matches_account")]

    operations = [
        append_only("ledger_journalentry"),
        append_only("ledger_posting"),
        migrations.RunSQL(
            sql=ZERO_SUM,
            reverse_sql="""
                DROP TRIGGER journal_entry_balances ON ledger_journalentry;
                DROP TRIGGER posting_balances ON ledger_posting;
                DROP FUNCTION check_journal_balances();
            """,
        ),
    ]
