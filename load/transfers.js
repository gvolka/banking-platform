// 1,000 transfers at the same moment, each sent twice as a flaky phone would.
// Afterwards the bank must hold exactly as much money as before.
//
//   docker compose -f docker-compose.yml -f docker-compose.load.yml run --rm k6

import crypto from "k6/crypto";
import encoding from "k6/encoding";
import http from "k6/http";
import { check, fail } from "k6";
import { Counter } from "k6/metrics";

const CUSTOMERS = Number(__ENV.CUSTOMERS || 50);
const TRANSFERS = Number(__ENV.TRANSFERS || 1000);
const START_BALANCE = 100_000;
const [IDENTITY, CORE, PAYMENTS] = ["identity", "core", "payments"].map((s) => `http://${s}:8000`);

const posted = new Counter("transfers_posted");
const replayed = new Counter("transfers_replayed");

export const options = {
  setupTimeout: "120s",
  teardownTimeout: "60s",
  scenarios: {
    burst: { executor: "per-vu-iterations", vus: TRANSFERS, iterations: 1, maxDuration: "60s" },
  },
  thresholds: {
    checks: ["rate==1"],
    transfers_posted: [`count==${TRANSFERS}`],
    transfers_replayed: [`count==${TRANSFERS}`],
  },
};

const json = (headers) => ({ headers: { "Content-Type": "application/json", ...headers } });
const bearer = (token) => ({ Authorization: `Bearer ${token}` });
const uuid = () =>
  [...new Uint8Array(crypto.randomBytes(16))].map((b) => b.toString(16).padStart(2, "0")).join("");

function serviceToken() {
  const part = (value) => encoding.b64encode(JSON.stringify(value), "rawurl");
  const now = Math.floor(Date.now() / 1000);
  const body = `${part({ alg: "HS256", typ: "JWT" })}.${part({ iss: "load-test", aud: "core", exp: now + 60 })}`;
  const signature = crypto.hmac("sha256", __ENV.INTERNAL_SERVICE_SECRET, body, "base64rawurl");
  return { Authorization: `Service ${body}.${signature}` };
}

function all(requests, expected) {
  const responses = http.batch(requests);
  for (const response of responses) {
    if (response.status !== expected) fail(`${response.url}: ${response.status} ${response.body}`);
  }
  return responses.map((response) => (response.body ? response.json() : null));
}

const post = (url, body, headers) => ["POST", url, JSON.stringify(body), json(headers)];

export function setup() {
  const run = uuid().slice(0, 8);
  const people = [...Array(CUSTOMERS).keys()].map((n) => ({
    email: `load-${run}-${n}@example.com`,
    password: "load-test-passphrase",
  }));
  all(people.map((p) => post(`${IDENTITY}/v1/auth/signup`, p)), 201);
  const logins = all(people.map((p) => post(`${IDENTITY}/v1/auth/login`, p)), 200);
  const details = { full_name: "Load Tester", date_of_birth: "1990-01-01", address: "1 Test Street" };
  all(logins.map((l) => post(`${IDENTITY}/v1/me/kyc`, details, bearer(l.access))), 201);
  const tokens = all(logins.map((l) => post(`${IDENTITY}/v1/auth/refresh`, { refresh: l.refresh })), 200)
    .map((pair) => pair.access);

  const mine = { currency: "GBP", name: "Main" };
  const accounts = all(tokens.map((t) => post(`${CORE}/v1/accounts`, mine, bearer(t))), 201);
  const bank = all([post(`${CORE}/internal/accounts/system`, { code: "suspense", currency: "GBP" }, serviceToken())], 200)[0];
  all(accounts.map((account) => post(`${CORE}/internal/journals`, {
    idem_key: `load-${account.id}`,
    type: "adjustment",
    lines: [
      { account_id: bank.id, amount_minor: -START_BALANCE },
      { account_id: account.id, amount_minor: START_BALANCE },
    ],
  }, serviceToken())), 201);

  // Everyone pays the next person round the circle
  const payees = all(tokens.map((token, n) => {
    const next = accounts[(n + 1) % CUSTOMERS];
    const { sort_code, account_number } = next;
    return post(`${PAYMENTS}/v1/payees`, { name: "Load Tester", sort_code, account_number }, bearer(token));
  }), 201);
  return accounts.map((account, n) => ({ token: tokens[n], account: account.id, payee: payees[n].id }));
}

export default function (people) {
  const person = people[__VU % people.length];
  const body = {
    source_account_id: person.account,
    payee_id: person.payee,
    amount_minor: 1 + (__VU % 500),
    reference: "Load test",
  };
  const headers = { ...bearer(person.token), "Idempotency-Key": uuid() };
  const send = () => http.post(`${PAYMENTS}/v1/transfers`, JSON.stringify(body), {
    ...json(headers),
    timeout: "60s",
  });

  const [first, second] = [send(), send()];
  check(first, { "transfer posted": (r) => r.status === 201 });
  check(second, {
    "retry got the same answer": (r) => r.status === 201 && r.json("id") === first.json("id"),
    "retry was a replay": (r) => r.headers["Idempotent-Replayed"] === "true",
  });
  if (first.status === 201) posted.add(1);
  if (second.headers["Idempotent-Replayed"] === "true") replayed.add(1);
}

export function teardown(people) {
  const headers = serviceToken();
  const accounts = all(people.map((p) => ["GET", `${CORE}/internal/accounts/${p.account}`, null, { headers }]), 200);
  const total = accounts.reduce((sum, account) => sum + account.ledger_balance, 0);
  const held = accounts.reduce((sum, account) => sum + account.ledger_balance - account.available_balance, 0);
  console.log(`money before: ${CUSTOMERS * START_BALANCE}, money after: ${total}, still on hold: ${held}`);
  if (total !== CUSTOMERS * START_BALANCE || held !== 0) fail("the money does not add up");
}
