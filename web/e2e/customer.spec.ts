import { type Browser, expect, test } from "@playwright/test";
import { accountOf, addPayee, join, openAccount, pay, topUp, totp } from "./helpers";

/** A second person, with an account to send money to. */
async function someoneToPay(browser: Browser, name: string) {
  const page = await (await browser.newContext()).newPage();
  await join(page, name);
  await openAccount(page);
  const account = await accountOf(page);
  return { page, account };
}

test("sign up, top up and pay someone", async ({ page, browser }) => {
  const sam = await someoneToPay(browser, "Sam Taylor");
  await join(page, "Nadia Brooks");
  await expect(page.getByRole("heading", { name: "Hello, Nadia" })).toBeVisible();
  await openAccount(page);
  await topUp(page, "100");

  // A small typing mistake gets the right name offered
  await addPayee(page, "Sam Tayler", sam.account);
  await page.getByRole("button", { name: "Use Sam Taylor" }).click();
  await page.getByRole("button", { name: "Check and add" }).click();
  await expect(page.getByRole("button", { name: "Remove Sam Taylor" })).toBeVisible();

  await pay(page, "12.34", "Lunch");
  await expect(page.getByText("£12.34 is on its way to Sam Taylor")).toBeVisible();
  await page.getByRole("link", { name: "See the account" }).click();
  await expect(page.getByText("£87.66").first()).toBeVisible();
  await page.getByLabel("Search transactions").fill("lunch");
  await expect(page.getByText("-£12.34")).toBeVisible();
  await expect(page.getByText("+£100.00")).toBeHidden();

  await sam.page.goto("/");
  await expect(sam.page.getByRole("link", { name: /Current account/ })).toContainText("£12.34");
});

test("losing the connection never pays twice", async ({ page, browser }) => {
  const sam = await someoneToPay(browser, "Sam Taylor");
  await join(page, "Nadia Brooks");
  await openAccount(page);
  await topUp(page, "50");
  await addPayee(page, "Sam Taylor", sam.account);
  await expect(page.getByRole("button", { name: "Remove Sam Taylor" })).toBeVisible();

  // The bank gets the first request, but the answer never makes it back
  let dropped = false;
  await page.route("**/bff/payments/transfers", async (route) => {
    if (dropped) return route.continue();
    dropped = true;
    await route.fetch();
    await route.abort("connectionreset");
  });
  await pay(page, "20", "Once only");
  await expect(page.getByText("You seem to be offline")).toBeVisible();
  await page.getByRole("button", { name: "Send £20.00" }).click();
  await expect(page.getByText("£20.00 is on its way")).toBeVisible();

  expect((await accountOf(page)).available_balance).toBe(30_00);
  expect((await accountOf(sam.page)).available_balance).toBe(20_00);
});

test("large payments need two-step login", async ({ page, browser }) => {
  const sam = await someoneToPay(browser, "Sam Taylor");
  await join(page, "Nadia Brooks");
  await openAccount(page);
  await topUp(page, "1000");
  await addPayee(page, "Sam Taylor", sam.account);
  await expect(page.getByRole("button", { name: "Remove Sam Taylor" })).toBeVisible();

  await pay(page, "600", "Deposit");
  await expect(page.getByRole("heading", { name: "Turn on two-step login first" })).toBeVisible();
  await page.getByRole("link", { name: "Set it up" }).click();

  await page.getByRole("button", { name: "Turn on" }).click();
  await page.getByRole("button", { name: "I have one" }).click();
  const secret = await page.locator("dialog .font-mono").innerText();
  await page.getByLabel("Code").fill(totp(secret));
  await page.getByRole("dialog").getByRole("button", { name: "Turn on" }).click();
  await page.getByRole("button", { name: "I've saved them" }).click();

  await pay(page, "600", "Deposit");
  await expect(page.getByText("£600.00 is on its way")).toBeVisible();
});

test("a declined card takes nothing", async ({ page }) => {
  await join(page, "Nadia Brooks");
  await openAccount(page);
  await page.goto("/top-up");
  await page.getByLabel("Amount in GBP").fill("10");
  await page.getByLabel("Card").selectOption("declined");
  await page.getByRole("main").getByRole("button", { name: "Top up" }).click();
  await expect(page.getByText("The card was declined")).toBeVisible();
  expect((await accountOf(page)).available_balance).toBe(0);
});

test("statements download and tokens stay out of reach", async ({ page }) => {
  await join(page, "Nadia Brooks");
  await openAccount(page);
  await page.getByRole("link", { name: /Current account/ }).click();
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download PDF" }).click();
  expect((await download).suggestedFilename()).toContain(".pdf");

  expect(await page.evaluate(() => document.cookie)).toBe("");
  // Another site can't use the session, and the login API doesn't hand tokens to a page
  const foreign = { headers: { origin: "https://evil.example" }, data: {} };
  expect((await page.request.post("/bff/core/accounts", foreign)).status()).toBe(403);
  expect((await page.request.post("/bff/identity/auth/refresh", { data: {} })).status()).toBe(404);
});
