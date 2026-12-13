import { defineConfig } from "@playwright/test";

// Starts the real API (which also serves the built dashboard at /app/) and drives it in a browser.
// Locally: PW_CHANNEL=chrome PW_PYTHON=../.venv/bin/python npx playwright test
const PORT = 8123;
export default defineConfig({
  testDir: "./e2e",
  timeout: 180_000,
  expect: { timeout: 90_000 },
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    channel: process.env.PW_CHANNEL || undefined,
    viewport: { width: 1440, height: 900 },
    trace: "retain-on-failure",
  },
  webServer: {
    command: `${process.env.PW_PYTHON || "python"} -m uvicorn src.api.app:app --port ${PORT}`,
    cwd: "..",
    url: `http://127.0.0.1:${PORT}/health`,
    timeout: 300_000,
    reuseExistingServer: !process.env.CI,
    env: { GOLDENHOUR_NO_WARM: "1", PYTHONPATH: "." },
  },
});
