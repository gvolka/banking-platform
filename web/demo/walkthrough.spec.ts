import { type Page, expect, test } from "@playwright/test";
import {
  ADMIN_SECRET,
  accountOf,
  addPayee,
  call,
  join,
  login,
  openAccount,
  topUp,
  totp,
} from "../e2e/helpers";

const GRAFANA = "http://localhost:3300";

/** One line at the bottom of the screen that says what is going on. */
async function say(page: Page, text: string, seconds = 3) {
  await page.evaluate((words) => {
    const id = "demo-caption";
    const bar = document.getElementById(id) ?? document.createElement("div");
    bar.id = id;
    bar.textContent = words;
    Object.assign(bar.style, {
      position: "fixed",
      left: "50%",
      bottom: "24px",
      transform: "translateX(-50%)",
      maxWidth: "80%",
      padding: "12px 22px",
      borderRadius: "12px",
      background: "#10201e",
      color: "#fff",
      font: "500 19px system-ui",
      zIndex: "2147483647",
      boxShadow: "0 6px 24px rgb(0 0 0 / .35)",
    });
    // Dialogs sit above everything else, so the caption goes inside an open one
    (document.querySelector("dialog[open]") ?? document.body).append(bar);
  }, text);
  await page.waitForTimeout(seconds * 1000);
}

test("walkthrough", async ({ page, browser }) => {
  const start = Date.now();
  const friend = await (await browser.newContext()).newPage();
  await join(friend, "Sam Taylor");
  await openAccount(friend);
  const sam = await accountOf(friend);

  await page.goto("/signup");
  console.log(`Cut the first ${(Date.now() - start) / 1000} seconds`);
  await say(page, "Ledgerly, a bank with pretend money and real bookkeeping");
  const email = await join(page, "Nadia Brooks");
  await page.getByRole("heading", { name: "Hello, Nadia" }).waitFor();
  await say(page, "Signed up, and past a pretend identity check");
  await openAccount(page);
  await topUp(page, "250");
  await say(page, "Topped up with a test card. The money arrives by webhook");

  await page.goto("/payees");
  await say(page, "New payees get their name checked, like at a real UK bank", 2);
  await addPayee(page, "Sam Tayler", sam);
  await page.getByRole("button", { name: "Use Sam Taylor" }).waitFor();
  await say(page, "A typing mistake, caught before any money moves");
  await page.getByRole("button", { name: "Use Sam Taylor" }).click();
  await page.getByRole("button", { name: "Check and add" }).click();
  await page.getByRole("button", { name: "Remove Sam Taylor" }).waitFor();

  const before = Math.floor(Date.now() / 1000);
  let dropped = false;
  await page.route("**/bff/payments/transfers", async (route) => {
    if (dropped) return route.continue();
    dropped = true;
    await route.fetch();
    await route.abort("connectionreset");
  });
  await page.goto("/pay");
  await page.getByLabel("Amount in GBP").fill("40");
  await page.getByLabel("Reference").fill("Concert tickets");
  await page.getByRole("button", { name: "Continue" }).click();
  await say(page, "Now the connection drops, after the bank got the payment", 2.5);
  await page.getByRole("button", { name: "Send £40.00" }).click();
  await page.getByText("You seem to be offline").waitFor();
  await say(page, "Did it go through? Nobody knows, so try again");
  await page.getByRole("button", { name: "Send £40.00" }).click();
  await page.getByText("is on its way").waitFor();
  await say(page, "Same key, same answer. The bank recognised the retry", 2.5);
  await page.getByRole("link", { name: "See the account" }).click();
  await expect(page.getByText("£210.00").first()).toBeVisible();
  await say(page, "£250 minus £40 is £210. Paid once, not twice", 3.5);

  // Wait for the trace to arrive before opening it
  const query = encodeURIComponent(
    '{resource.service.name="payments" && name=~"POST.*transfers"} && {resource.service.name="notifications"}',
  );
  let trace = "";
  await expect(async () => {
    const answer = await page.request.get(
      `${GRAFANA}/api/datasources/proxy/uid/tempo/api/search?q=${query}&limit=1&start=${before}&end=${Math.floor(Date.now() / 1000)}`,
    );
    trace = (await answer.json()).traces[0].traceID;
  }).toPass({ timeout: 45_000 });
  const panes = JSON.stringify({
    a: {
      datasource: "tempo",
      queries: [{ refId: "A", queryType: "traceql", query: trace }],
      range: { from: "now-1h", to: "now" },
    },
  });
  await page.goto(`${GRAFANA}/explore?schemaVersion=1&panes=${encodeURIComponent(panes)}`);
  await page.getByText("POST v1/transfers").first().waitFor();
  await page.getByText("Service & Operation").scrollIntoViewIfNeeded();
  await page.mouse.move(700, 500);
  await page.mouse.wheel(0, 500);
  await say(page, "That payment, traced through payments, core and notifications", 5);
  await page.goto(`${GRAFANA}/d/ledgerly/ledgerly`);
  await page.getByText("Books balance").waitFor();
  await page.waitForTimeout(1500);
  await say(page, "The dashboard. An alert goes off if the books ever stop balancing", 4);

  await page.goto("/");
  await call(page, "core/accounts");
  await page.context().clearCookies();
  await login(page, "admin@ledgerly.test");
  await page.getByLabel("Code").fill(totp(ADMIN_SECRET));
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("link", { name: "Customers" }).click();
  await page.getByLabel("Email").fill(email);
  await page.getByRole("link", { name: email }).click();
  const row = page.getByRole("row", { name: /Concert tickets/ });
  await row.waitFor();
  await say(page, "Staff side: the wrong person got paid, so we reverse it", 2.5);
  await row.getByRole("button", { name: "Reverse" }).click();
  await page.getByLabel("Reason").fill("Sent to the wrong person");
  await say(page, "A reversal adds a new entry. History never changes", 2.5);
  await page.getByRole("dialog").getByRole("button", { name: "Reverse" }).click();
  await row.getByText("Reversed", { exact: true }).waitFor();
  await page.getByRole("link", { name: "Audit log" }).click();
  await page.getByLabel("About").selectOption("payments");
  await page.getByText("Sent to the wrong person").first().waitFor();
  await say(page, "Who did what, and why, in a log nobody can edit");
  await page.getByRole("link", { name: "The books" }).click();
  await page.getByRole("button", { name: "Check them now" }).click();
  await page.getByText("Everything adds up").waitFor();
  await say(page, "And the books still balance, to the penny", 4);
});
