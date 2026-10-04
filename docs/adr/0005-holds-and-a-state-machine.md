# 5. Holds and a state machine, not a distributed transaction

**Decided.** A payment moves through saved states: created, risk check, hold placed, posted. Core
first sets the money aside, then moves it. A worker picks up anything that stopped halfway.

**What if it crashes between the debit and the credit?** There is no between. Both are postings in
one journal entry, in one transaction, in one database. The only gaps are between services, and there
the payment is in a saved state, its next step is safe to repeat, and the worker repeats it.

**Why not two-phase commit.** It keeps locks open across services, so one slow service stops
the others.

**The price.** For a moment money is on hold and not yet sent, and the app has to show that. Holds
run out by themselves, so a payment that never recovers gives the money back.
