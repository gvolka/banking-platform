# 6. An outbox instead of writing to Kafka directly

**Decided.** Events go into an outbox table in the same transaction as the change they describe. A
separate process sends them to Kafka and marks them as sent.

**Why.** Writing to the database and then to Kafka fails in between sooner or later. Then a payment
happened that nobody hears about, or an event describes a payment that was rolled back.

**The price.** An event can arrive twice, when the process stops after sending and before marking. So
readers remember the ids they've handled. Notifications does, which is why nobody gets two emails
about one payment. Events are also a little late, and there's an alert for when that becomes a lot.
