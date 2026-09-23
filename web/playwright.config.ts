import { defineConfig, devices } from "@playwright/test";

/** Runs against the whole bank: `docker compose up` first. */
export default defineConfig({
  testDir: "e2e",
  timeout: 60_000,
  expect: { timeout: 15_000 },
  workers: 2,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  use: {
    baseURL: process.env.WEB_URL ?? "http://localhost:8080",
    // Set PW_CHANNEL=chrome to use the Chrome you already have
    channel: process.env.PW_CHANNEL,
    trace: "retain-on-failure",
  },
  projects: [{ name: "chrome", use: { ...devices["Desktop Chrome"] } }],
});
