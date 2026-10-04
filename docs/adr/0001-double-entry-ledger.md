# 1. A double-entry ledger, not a balance column

**Decided.** Every movement of money is a journal entry with two or more postings that add up to
zero in each currency. Postings are never changed or deleted.

**Why.** With a balance column, a bug overwrites the only evidence. With postings, the balance can
always be worked out again from the start, and money can't appear without coming from somewhere.
Card top-ups come from a system account, so even those have two sides.

**How it's enforced.** By the database, not only by the code. A deferred constraint trigger checks
the sum when the transaction commits, and other triggers refuse `UPDATE`, `DELETE` and `TRUNCATE`.
See [0004_ledger_rules.py](../../services/core/ledger/migrations/0004_ledger_rules.py).

**The price.** Adding up postings on every read would be slow, so there is also a stored balance per
account, updated in the same transaction. A nightly job adds everything up again and compares.
Mistakes need a second entry that reverses the first, and can't just be edited away.
