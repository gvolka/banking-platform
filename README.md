# Ledgerly

A bank you can run on your laptop, with pretend money and real bookkeeping. Sign up, pass an identity
check, top up with a test card, and send money to someone. Underneath is a double-entry ledger that
the database itself keeps balanced, payments that are safe to retry, and events that never get lost.

It's a portfolio project. It isn't a real bank, and it must not hold real money or real people's
details.

![The accounts page](docs/images/home.png)

**[Watch the one-minute demo](docs/demo.mp4)**: a payment that loses its connection and still only
goes out once, the same payment traced through every service, and staff reversing it.

## Try it

You need Docker.

```sh
docker compose up -d --build
```

The first time takes a few minutes. Then open <http://localhost:8080> and log in, or sign up as
someone new. Everyone's password is `ledgerly-demo-2027`.

| Who | Email |
| --- | --- |
| A customer with some history | `alice@ledgerly.test` |
| Someone to pay | `bob@ledgerly.test` |
| Someone whose identity check is waiting for staff | `rita@ledgerly.test` |
| Staff | `admin@ledgerly.test` |

Staff also need a code. Add `JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP` to an authenticator app, or run:

```sh
docker compose exec -e DEMO=true identity python manage.py seed_demo --code
```

Emails don't leave your laptop. Read them at <http://localhost:8025>. The API docs are at
`/api/identity/docs`, `/api/core/docs` and `/api/payments/docs`.

## How it fits together

```mermaid
flowchart LR
  browser([Browser]) --> gateway[Gateway<br/>nginx]
  gateway --> web[Web app<br/>Next.js]
  web --> gateway
  gateway --> identity[Identity<br/>login, MFA, KYC]
  gateway --> payments[Payments<br/>transfers, cards, FX, fraud]
  gateway --> core[Core<br/>accounts, ledger]
  payments --> core
  payments --> identity
  stripe([Stripe test mode<br/>or a stand-in]) --> gateway
  identity & core & payments -. outbox .-> kafka[(Kafka)]
  kafka -.-> notifications[Notifications<br/>email]
```

Every service has its own Postgres database and user. Redis holds rate limits and nothing that matters.

| Folder | What's in it |
| --- | --- |
| [services/](services) | The four Django services |
| [libs/common/](libs/common) | What they share: errors, tokens, outbox, audit log, metrics, tracing |
| [web/](web) | The customer app, the staff console and the browser tests |
| [infra/](infra) | Kubernetes and Terraform for AWS. Valid, but never deployed |
| [docs/](docs) | Design decisions, security checklist, data policy |

![The staff console](docs/images/staff.png)

## Design decisions

Each one is a page, with what it costs:

1. [A double-entry ledger, not a balance column](docs/adr/0001-double-entry-ledger.md)
2. [Money is a whole number of pennies](docs/adr/0002-integer-minor-units.md)
3. [Lock the balances, always in the same order](docs/adr/0003-lock-balances-in-order.md)
4. [Every payment has an idempotency key](docs/adr/0004-idempotency-keys.md)
5. [Holds and a state machine, not a distributed transaction](docs/adr/0005-holds-and-a-state-machine.md)
6. [An outbox instead of writing to Kafka directly](docs/adr/0006-transactional-outbox.md)
7. [Three services, split by what must never break](docs/adr/0007-few-services.md)
8. [The browser never sees a token](docs/adr/0008-tokens-stay-on-the-server.md)

## Does the money add up?

[A k6 test](load/transfers.js) sends 1,000 transfers at the same moment between 50 customers, and
sends every one of them twice. On a laptop, with everything running on that one machine:

| | |
| --- | --- |
| Transfers sent | 1,000 of 1,000 |
| Repeats recognised as repeats | 1,000 of 1,000 |
| Failed requests | 0 |
| Speed | About 60 transfers a second, each with its repeat |
| Slowest 5% of requests | 8.8 seconds or more, while 1,000 people wait in line |
| Ledger afterwards | Balanced |

```sh
docker compose -f docker-compose.yml -f docker-compose.load.yml up -d --wait
docker compose -f docker-compose.yml -f docker-compose.load.yml run --rm k6
docker compose exec core python manage.py reconcile
```

## Tests

- **244 Python tests** against a real Postgres. Some make up random entries and check that the
  ledger always balances, others race payments against each other.
- **7 browser tests** against the whole bank. One cuts the connection halfway through a payment and
  checks it was only paid once.

```sh
uv sync --all-packages
cd web && npm ci && npx playwright install chromium && npm run e2e
```

The Python tests need a few settings, which are in [the CI file](.github/workflows/ci.yml). The
browser tests sign up many people from one address, so start the bank with `THROTTLE_SCALE=20` for
them, or the login limits will stop them.

## See inside

```sh
docker compose -f docker-compose.yml -f docker-compose.monitoring.yml up -d --wait
```

Then open <http://localhost:3300>. The dashboard says whether the books balance and which payments are
stuck. Every payment can be followed from the first request to the email, across Kafka.

![One payment, traced through payments and core](docs/images/trace.png)

## What's missing

- Nothing has been deployed. The AWS files pass validation, and that's all they've been through.
- Top-ups were only tested against the stand-in for Stripe. Put test keys in `.env` for the real one.
- Customers can't close an account, and old identity records aren't deleted by themselves yet.
- The [security checklist](docs/security.md) lists the known gaps, such as unconfirmed emails.

## Development history

The 63 commits reconstruct the project in stages. The times of day are simulated.
The Python and npm lockfiles use versions available by each listed date.
These historical versions have known vulnerabilities. Use them only for local testing.
Django migration headers retain their December 2026 generation dates.
