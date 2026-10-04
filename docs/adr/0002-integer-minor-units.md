# 2. Money is a whole number of pennies

**Decided.** Amounts are integers in the currency's smallest unit, with the currency next to them:
in the database, in the API and in the browser.

**Why.** `0.1 + 0.2` is not `0.3` in floating point. Decimals fix that, but invite the question of
how many places and leave rounding to whoever touches the number last.

**Currency exchange** is the one place that rounds. The rate is a decimal, the bought amount is
rounded once when the quote is made, and that whole number is what gets posted. Each currency
balances on its own through an exchange account, so rounding can't create money.

**The price.** Every client has to know where the decimal point goes. The web app does that in one
file, [format.ts](../../web/lib/format.ts), and reads typed amounts digit by digit.
