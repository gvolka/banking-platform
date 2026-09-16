"""Checks the books against themselves.

The application and the database both already refuse to break these rules. This is for the day
one of them is wrong: a bug, a bad migration, someone with a database console.

Each check is one SQL statement, so it sees one consistent moment even while money is moving.
"""

import logging

from django.db import connection

from ledger.models import Reconciliation

log = logging.getLogger(__name__)

CHECKS = {
    "currency_does_not_sum_to_zero": """
        SELECT currency, sum(amount_minor) FROM ledger_posting
        GROUP BY currency HAVING sum(amount_minor) <> 0
    """,
    "journal_does_not_sum_to_zero": """
        SELECT journal_id, currency, sum(amount_minor) FROM ledger_posting
        GROUP BY journal_id, currency HAVING sum(amount_minor) <> 0
    """,
    "journal_without_two_postings": """
        SELECT entry.id, count(posting.id) FROM ledger_journalentry entry
        LEFT JOIN ledger_posting posting ON posting.journal_id = entry.id
        GROUP BY entry.id HAVING count(posting.id) < 2
    """,
    "balance_differs_from_postings": """
        SELECT balance.account_id, balance.ledger_minor, coalesce(sum(posting.amount_minor), 0)
        FROM ledger_accountbalance balance
        LEFT JOIN ledger_posting posting ON posting.account_id = balance.account_id
        GROUP BY balance.account_id, balance.ledger_minor
        HAVING balance.ledger_minor <> coalesce(sum(posting.amount_minor), 0)
    """,
    "held_differs_from_holds": """
        SELECT balance.account_id, balance.held_minor, coalesce(sum(hold.amount_minor), 0)
        FROM ledger_accountbalance balance
        LEFT JOIN ledger_hold hold
            ON hold.account_id = balance.account_id AND hold.status = 'active'
        GROUP BY balance.account_id, balance.held_minor
        HAVING balance.held_minor <> coalesce(sum(hold.amount_minor), 0)
    """,
    "customer_account_below_zero": """
        SELECT balance.account_id, balance.ledger_minor FROM ledger_accountbalance balance
        JOIN ledger_account account ON account.id = balance.account_id
        WHERE account.kind = 'customer' AND balance.ledger_minor < 0
    """,
}


def reconcile():
    problems = []
    with connection.cursor() as cursor:
        for name, sql in CHECKS.items():
            cursor.execute(sql)
            problems += [
                {"check": name, "found": [str(value) for value in row]}
                for row in cursor.fetchmany(100)
            ]
        cursor.execute("SELECT count(*) FROM ledger_posting")
        postings = cursor.fetchone()[0]
    result = Reconciliation.objects.create(
        ok=not problems, postings_checked=postings, problems=problems
    )
    if problems:
        log.error("reconciliation found %s problems: %s", len(problems), problems[:5])
    return result
