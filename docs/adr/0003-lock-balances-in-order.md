# 3. Lock the balances, always in the same order

**Decided.** Posting an entry locks the balance rows of the accounts it touches with
`SELECT ... FOR NO KEY UPDATE`, ordered by account id. Everything runs at Postgres's normal
isolation level.

**Why a lock.** Two payments that both read £100 and both spend £80 must not both succeed. The
second one has to wait and see £20.

**Why in order.** If A pays B while B pays A, and each locks its own account first, they wait for
each other forever. Sorted ids make that impossible.

**Why not `SERIALIZABLE`.** It gives the same guarantee, but fails transactions when they clash, so
every caller needs a retry loop. Under many payments from one account that means mostly retries.

**Why `NO KEY`.** A plain `FOR UPDATE` also blocks inserts that only point at the account.

**The price.** One very busy account is a queue. The way out is to split it into several
sub-accounts and add them up when reading. That isn't built, because nothing here needs it.
