# 7. Three services, split by what must never break

**Decided.** Identity knows who people are, Core keeps the books, and Payments decides what should
happen. Notifications only listens to events. Each has its own database and its own database user.

**Why not one app.** For this size, one well-organised app would be less work, and at a real company
of three people it would be the right answer. The split is here because the borders are the
interesting part: Core knows nothing about cards, fraud or customers' names, so it stays small enough
to check by reading it.

**Why not more.** Every border adds a way to fail halfway. Payees, standing orders, top-ups and
exchange all share the payment engine, so they share a service.

**Talking to each other.** A direct call when the answer is needed now, with a token that lasts one
minute. An event when it isn't.
