// End to end against the running API (docker compose up).
import { expect, test } from "@playwright/test";

test.afterEach(async ({ request }) => {
  await request.put("/api/v1/settings/crews/a01", { data: { crews_total: null } });
});

test("data sources show sync status and age", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Data sources" }).click();
  const table = page.getByTestId("sources-table");
  await expect(table.getByRole("row", { name: /OpenStreetMap/ })).toContainText("Synced");
  await expect(table.getByRole("row", { name: /Open-Meteo/ })).toContainText("every 6 h");
  await expect(table.getByRole("row", { name: /Google Maps/ })).toContainText("Not loaded");
  await expect(page.getByText("Station check against OpenStreetMap")).toBeVisible();
  await page.screenshot({ path: "../board/shots/P6-13/data-sources.png" });
});

test("settings: base crews are stored on the server; the language is kept", async ({ page, request }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Settings" }).click();
  const input = page.getByLabel(/Crews at ЦСМП София/);
  await input.fill("3");
  await expect(page.getByText("(list: 8)")).toBeVisible();
  await expect.poll(async () => {
    const s = (await (await request.get("/api/v1/stations")).json()).stations.find((x: { id: string }) => x.id === "a01");
    return s.crews_total;
  }).toBe(3);
  await page.screenshot({ path: "../board/shots/P6-13/settings.png" });

  await page.getByRole("radio", { name: "Български" }).check();
  await page.reload();
  await page.getByRole("button", { name: "Настройки" }).click();                 // the app is now in Bulgarian
  await expect(page.getByRole("radio", { name: "Български" })).toBeChecked();
  await expect(page.locator("html")).toHaveAttribute("lang", "bg");
  await expect(page.getByRole("heading", { name: "Език" })).toBeVisible();
  await page.screenshot({ path: "../board/shots/P7-05/settings-bg.png" });
  await page.getByRole("button", { name: "Карта" }).click();
  await page.waitForFunction(() => {
    const m = (window as unknown as { __sctMap?: import("maplibre-gl").Map }).__sctMap;
    try { return !!m && m.loaded() && !m.isMoving(); } catch { return false; }
  }, undefined, { timeout: 60_000 });
  await page.screenshot({ path: "../board/shots/P7-05/map-bg.png" });
  await page.getByRole("button", { name: "Настройки" }).click();
  await page.getByRole("radio", { name: "English" }).check();
});
