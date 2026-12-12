// quality/acceptance: checks A1–A13 through the UI on the real data. They run against their own stack:
// SCT_API_URL (the API with its worker) and SCT_TILES_URL (the tiles service) of a database with the real data.
import { defineConfig } from "@playwright/test";

const env = (globalThis as { process?: { env: Record<string, string | undefined> } }).process?.env ?? {};

export default defineConfig({
  testDir: "./acceptance",
  workers: 1,
  timeout: 20 * 60_000,                       // real runs: recommend alone takes minutes
  expect: { timeout: 60_000 },
  use: { baseURL: "http://localhost:4174", viewport: { width: 1280, height: 800 }, acceptDownloads: true, actionTimeout: 60_000 },
  webServer: {
    command: "npm run build && npx vite preview --port 4174 --strictPort",
    url: "http://localhost:4174",
    reuseExistingServer: true,
    timeout: 180_000,
    env: { SCT_API_URL: env.SCT_API_URL ?? "http://127.0.0.1:8000", SCT_TILES_URL: env.SCT_TILES_URL ?? "http://127.0.0.1:3000" },
  },
});
