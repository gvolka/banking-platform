import { createHmac, randomUUID } from "node:crypto";
import { type Page, expect } from "@playwright/test";

export const PASSWORD = "ledgerly-demo-2027";
export const ADMIN_SECRET = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP";

/** The code an authenticator app would show right now. */
export function totp(secret: string) {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const bits = [...secret].map((c) => alphabet.indexOf(c).toString(2).padStart(5, "0")).join("");
  const key = Buffer.from((bits.match(/.{8}/g) ?? []).map((byte) => parseInt(byte, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000)));
  const digest = createHmac("sha1", key).update(counter).digest();
  const start = digest[19] & 15;
  return String((digest.readUInt32BE(start) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}

export async function login(page: Page, email: string) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Log in" }).click();
}

/** Signs up someone new and takes them through the identity check. */
export async function join(page: Page, name: string) {
  const email = `e2e-${randomUUID().slice(0, 12)}@ledgerly.test`;
  await page.goto("/signup");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByLabel("Full name").fill(name);
  await page.getByLabel("Date of birth").fill("1994-03-12");
  await page.getByLabel("Home address").fill("1 Test Street, London");
  await page.getByRole("button", { name: "Check my details" }).click();
  return email;
}

export async function openAccount(page: Page) {
  await page.getByRole("button", { name: "Open an account" }).click();
  await page.getByRole("button", { name: "Open account" }).click();
  await expect(page.getByRole("link", { name: /Current account/ })).toBeVisible();
}

export async function topUp(page: Page, pounds: string) {
  await page.goto("/top-up");
  await page.getByLabel("Amount in GBP").fill(pounds);
  await page.getByRole("main").getByRole("button", { name: "Top up" }).click();
  await expect(page.getByText("The money is in your account")).toBeVisible();
}

/** Calls the API the way the page does, with the page's own session. */
export async function call<T>(page: Page, path: string, body?: object) {
  const origin = new URL(page.url()).origin;
  const response = body
    ? await page.request.post(`/bff/${path}`, {
        data: body,
        headers: { origin, "idempotency-key": randomUUID() },
      })
    : await page.request.get(`/bff/${path}`);
  expect(response.ok(), await response.text()).toBe(true);
  return (await response.json()) as T;
}

type Details = { sort_code: string; account_number: string };

export async function accountOf(page: Page) {
  const [account] = await call<(Details & { id: string; available_balance: number })[]>(
    page,
    "core/accounts",
  );
  return account;
}

export async function addPayee(page: Page, name: string, account: Details) {
  await page.goto("/payees");
  await page.getByRole("button", { name: "Add a payee" }).click();
  await page.getByLabel("Full name").fill(name);
  await page.getByLabel("Sort code").fill(account.sort_code);
  await page.getByLabel("Account number").fill(account.account_number);
  await page.getByRole("button", { name: "Check and add" }).click();
}

export async function pay(page: Page, amount: string, reference: string) {
  await page.goto("/pay");
  await page.getByLabel("Amount in GBP").fill(amount);
  await page.getByLabel("Reference").fill(reference);
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: /^Send £/ }).click();
}
