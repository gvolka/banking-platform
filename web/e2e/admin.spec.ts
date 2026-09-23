import { expect, test } from "@playwright/test";
import {
  ADMIN_SECRET,
  accountOf,
  addPayee,
  call,
  join,
  login,
  openAccount,
  pay,
  topUp,
  totp,
} from "./helpers";

test("staff review, freeze and reverse", async ({ page, browser }) => {
  test.setTimeout(120_000);
  const customer = await (await browser.newContext()).newPage();
  const friend = await (await browser.newContext()).newPage();
  const waiting = await (await browser.newContext()).newPage();

  // Someone whose identity check needs a person
  const waitingEmail = await join(waiting, "Robin Review");
  await expect(waiting.getByText("We're checking your details")).toBeVisible();

  // Many payments in a few minutes look like a stolen account
  await join(friend, "Sam Taylor");
  await openAccount(friend);
  const email = await join(customer, "Nadia Brooks");
  await openAccount(customer);
  await topUp(customer, "100");
  await addPayee(customer, "Sam Taylor", await accountOf(friend));
  await expect(customer.getByRole("button", { name: "Remove Sam Taylor" })).toBeVisible();
  const [payee] = await call<{ id: string }[]>(customer, "payments/payees");
  const source = await accountOf(customer);
  for (let n = 1; n <= 5; n++) {
    await call(customer, "payments/transfers", {
      source_account_id: source.id,
      payee_id: payee.id,
      amount_minor: 100,
      reference: `Quick ${n}`,
    });
  }
  await pay(customer, "7", "One too many");
  await expect(customer.getByText("We're checking this payment")).toBeVisible();

  await login(page, "admin@ledgerly.test");
  await page.getByLabel("Code").fill(totp(ADMIN_SECRET));
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("heading", { name: "Payments" })).toBeVisible();

  const act = async (label: string, reason: string) => {
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Reason").fill(reason);
    await dialog.getByRole("button", { name: label }).click();
    await expect(dialog).toBeHidden();
  };
  const open = async (who: string) => {
    await page.getByRole("link", { name: "Customers" }).click();
    await page.getByLabel("Email").fill(who);
    await page.getByRole("link", { name: who }).click();
  };

  await open(waitingEmail);
  await page.getByRole("button", { name: "Approve" }).click();
  await act("Approve", "Passport looks right");
  await expect(waiting.getByRole("heading", { name: "Hello, Robin" })).toBeVisible();

  await open(email);
  const review = page.getByRole("row", { name: /One too many/ });
  await review.getByRole("button", { name: "Approve" }).click();
  await act("Approve", "Spoke to the customer");
  await expect(review.getByText("Posted", { exact: true })).toBeVisible();
  expect((await accountOf(friend)).available_balance).toBe(12_00);

  await review.getByRole("button", { name: "Reverse" }).click();
  await act("Reverse", "Sent to the wrong person");
  await expect(review.getByText("Reversed", { exact: true })).toBeVisible();
  expect((await accountOf(friend)).available_balance).toBe(5_00);
  expect((await accountOf(customer)).available_balance).toBe(95_00);

  await page.getByRole("button", { name: "Freeze" }).click();
  await act("Freeze", "Card reported stolen");
  await expect(page.getByRole("button", { name: "Unfreeze" })).toBeVisible();
  await customer.goto("/");
  await expect(customer.getByText("Frozen")).toBeVisible();

  await page.getByRole("link", { name: "The books" }).click();
  await page.getByRole("button", { name: "Check them now" }).click();
  await expect(page.getByText("Everything adds up")).toBeVisible();

  await page.getByRole("link", { name: "Audit log" }).click();
  await page.getByLabel("About").selectOption("core");
  await expect(page.getByText("Card reported stolen").first()).toBeVisible();
});

test("customers can't open the staff pages", async ({ page }) => {
  await login(page, "alice@ledgerly.test");
  await expect(page.getByRole("heading", { name: "Hello, Alice" })).toBeVisible();
  expect((await page.request.get("/bff/identity/admin/customers")).status()).toBe(403);
  await page.goto("/admin");
  await expect(page.getByRole("heading", { name: "Hello, Alice" })).toBeVisible();
});
