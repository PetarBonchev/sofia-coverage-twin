/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The tiles service (core/stack rule 5); SCT_TILES_URL points elsewhere, e.g. for e2e runs.
const env = (globalThis as { process?: { env: Record<string, string | undefined> } }).process?.env ?? {};
const tilesUrl = env.SCT_TILES_URL ?? "http://127.0.0.1:3000";
// The API; SCT_API_URL points elsewhere, e.g. for the acceptance checks on their own stack.
const apiUrl = env.SCT_API_URL ?? "http://127.0.0.1:8000";

// Tiles may be kept by the browser, so reloads and revisits skip the download: a day for a URL naming its data version
// (a schema change can then take up to a day to show unless its URL changes too), 5 minutes for the newest version.
const tiles = {
  target: tilesUrl,
  rewrite: (p: string) => p.replace(/^\/tiles/, ""),
  configure: (proxy: { on: (e: "proxyRes", fn: (res: { statusCode?: number; headers: Record<string, unknown> }, req: { url?: string }) => void) => void }) => {
    proxy.on("proxyRes", (res, req) => {
      if (res.statusCode !== 200) return;
      res.headers["cache-control"] = /[?&]data_version=/.test(req.url ?? "") ? "public, max-age=86400" : "public, max-age=300";
    });
  },
};

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { "/api": apiUrl, "/tiles": tiles },
  },
  preview: {
    proxy: { "/api": apiUrl, "/tiles": tiles },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test-setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
