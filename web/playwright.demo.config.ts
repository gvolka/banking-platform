import { defineConfig, devices } from "@playwright/test";

const size = { width: 1280, height: 720 };

/** Records the demo video. Needs the monitoring containers too, and a login limit out of the way. */
export default defineConfig({
  testDir: "demo",
  timeout: 300_000,
  outputDir: "test-results/demo",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: "http://localhost:8080",
    channel: process.env.PW_CHANNEL,
    viewport: size,
    video: { mode: "on", size },
    launchOptions: { slowMo: 120 },
  },
});
