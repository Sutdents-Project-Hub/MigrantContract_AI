import { defineConfig, devices } from "@playwright/test";

const externalBase = process.env.PLAYWRIGHT_BASE_URL;
const baseURL = externalBase || "http://127.0.0.1:3138";

export default defineConfig({
  testDir: "./tests",
  outputDir: "/tmp/migrantcontract-ai-web-test-results",
  fullyParallel: false,
  retries: 0,
  reporter: "list",
  use: {
    baseURL,
    trace: "retain-on-failure",
  },
  projects: [
    { name: "desktop-chromium", use: { ...devices["Desktop Chrome"] } },
    {
      name: "mobile-chromium",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 390, height: 844 },
        hasTouch: true,
      },
    },
  ],
  webServer: externalBase
    ? undefined
    : {
        command:
          "./node_modules/.bin/next dev --hostname 127.0.0.1 --port 3138",
        url: "http://127.0.0.1:3138",
        reuseExistingServer: false,
        timeout: 120_000,
      },
});
