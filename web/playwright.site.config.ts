import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

const origin = "http://127.0.0.1";
const backend = `${origin}:8193`;
const secret = "test-only-signing-secret-not-for-deployment";
const server = (port: number, password: string, signingSecret = secret, vercel = false) => ({
  command: `./node_modules/.bin/next start --hostname 127.0.0.1 --port ${port}`,
  // Misconfigured servers intentionally return 503 even on /login.
  port,
  env: {
    SITE_PASSWORD: password,
    SITE_SESSION_SECRET: signingSecret,
    VERCEL: vercel ? "1" : "",
    BACKEND_BASE_URL: backend,
    MIGRANT_BACKEND_URL: "",
  },
});

export default defineConfig({
  testDir: "./site-tests",
  outputDir: "./test-results/site",
  projects: base.projects,
  use: { baseURL: `${origin}:3193`, trace: "off" },
  webServer: [
    {
      command: "cd ../backend && uv run --frozen uvicorn vercel_app:app --host 127.0.0.1 --port 8193 --no-access-log",
      url: `${backend}/healthz`,
      env: { MIGRANT_PROVIDER: "disabled", OPENAI_API_KEY: "", MIGRANT_REPLAY_FILES: "teaching" },
    },
    server(3193, "test-only-site"),
    server(3194, "test-only-rotated"),
    server(3195, "test-only-site", "test-only-rotated-secret"),
    server(3196, "test-only-site", ""),
    server(3197, "", ""),
    server(3198, "", secret, true),
    server(3199, "   ", secret, true),
    server(3200, "test-only-site", "   ", true),
    server(3201, "test-only-site", "", true),
  ],
});
