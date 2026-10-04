# 4. Every payment has an idempotency key

**Decided.** `POST /transfers` needs an `Idempotency-Key`. The key, the caller and a hash of the
request are saved first, and the answer is saved with them. Repeating the request gets the saved
answer. The same key with different details is an error.

**Why.** When a connection drops, nobody can tell whether the payment happened. Exactly-once
delivery doesn't exist. Trying again until there's an answer, and making a repeat harmless, does the
same job.

**All the way down.** Payments passes its own payment id to Core, where it's unique. So a retry
between services can't post twice either, even when Payments crashed before it wrote anything down.

**The price.** Keys are kept for 24 hours, so a retry two days later is a new payment.
