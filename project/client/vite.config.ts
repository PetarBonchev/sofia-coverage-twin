/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The tiles service (core/stack rule 5); SCT_TILES_URL points elsewhere, e.g. for e2e runs.
const env = (globalThis as { process?: { env: Record<string, string | undefined> } }).process?.env ?? {};
const tilesUrl = env.SCT_TILES_URL ?? "http://127.0.0.1:3000";
// The API; SCT_API_URL points elsewhere, e.g. for the acceptance checks on their own stack.
const apiUrl = env.SCT_API_URL ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { "/api": apiUrl, "/tiles": { target: tilesUrl, rewrite: (p: string) => p.replace(/^\/tiles/, "") } },
  },
  preview: {
    proxy: { "/api": apiUrl, "/tiles": { target: tilesUrl, rewrite: (p: string) => p.replace(/^\/tiles/, "") } },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test-setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
