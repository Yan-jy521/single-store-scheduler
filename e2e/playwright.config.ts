import { defineConfig } from "@playwright/test";

const useBundledChromium = process.env.E2E_USE_SYSTEM_CHROME === "false";

export default defineConfig({
  testDir: "./tests",
  timeout: 90_000,
  expect: { timeout: 10_000 },
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:8080",
    headless: true,
    ...(useBundledChromium ? {} : { channel: "chrome" }),
  },
});
