import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "tests",
  workers: 1,
  timeout: 60000,
  use: {
    baseURL: process.env.DEMO_URL || "http://127.0.0.1:5173",
    launchOptions: {
      executablePath: process.env.CHROMIUM,
    },
    viewport: { width: 1440, height: 1024 },
  },
  webServer: process.env.DEMO_URL ? undefined : [
    {
      command:
        "cd .. && .venv/bin/uvicorn intelligence.api.main:app --port 8031 --no-access-log",
      url: "http://127.0.0.1:8031/health",
      reuseExistingServer: true,
    },
    {
      command: "npm run dev",
      url: "http://127.0.0.1:5173",
      reuseExistingServer: true,
    },
  ],
});
