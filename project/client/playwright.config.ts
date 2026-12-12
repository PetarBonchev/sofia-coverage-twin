import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  // The map tests draw all of Sofia with software WebGL; in parallel they starve each other.
  workers: 1,
  timeout: 90_000,
  use: { baseURL: "http://localhost:4173", viewport: { width: 1280, height: 800 } },
  webServer: { command: "npm run build && npm run preview", url: "http://localhost:4173", reuseExistingServer: true, timeout: 120_000 },
});
