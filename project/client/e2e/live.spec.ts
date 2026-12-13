// P6-14: for the `now` scenario the results panel shows the 48-hour chart and the alert (live/logic rule 5).
import { expect, test, type Page } from "@playwright/test";

type W = { __sctMap: import("maplibre-gl").Map };

async function idle(page: Page) {
  await page.waitForFunction(() => {
    const m = (window as unknown as Partial<W>).__sctMap;
    try { return !!m && m.loaded() && !m.isMoving(); } catch { return false; }
  }, undefined, { timeout: 60_000 });
}

/** Sofia local time of a Date as an ISO string with its offset (winter: +02:00). */
const sofia = (d: Date) => {
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Sofia", year: "numeric", month: "2-digit",
    day: "2-digit", hour: "2-digit", hourCycle: "h23" }).formatToParts(d).map((x) => [x.type, x.value]));
  return `${p.year}-${p.month}-${p.day}T${p.hour}:00:00+02:00`;
};

function liveView(service: string) {
  const now = new Date(); now.setUTCMinutes(0, 0, 0);
  const at = (k: number) => sofia(new Date(now.getTime() + k * 3600e3));
  const kpi = service === "ambulance" ? "reached_8" : "reached_10";
  // a day curve: lower at night, a dip 14 hours ahead (the alert)
  const value = (k: number) => Math.round((46 + 6 * Math.sin((k / 24) * 2 * Math.PI) - (k === 14 ? 11 : 0)) * 10) / 10;
  const series = [
    ...Array.from({ length: 24 }, (_, i) => ({ at: at(i - 24), kpi, value: value(i - 24), kind: "past" })),
    { at: at(0), kpi, value: value(0), kind: "now" },
    ...Array.from({ length: 24 }, (_, i) => ({ at: at(i + 1), kpi, value: value(i + 1), kind: "forecast" })),
  ];
  const alertAt = at(14);
  const hour = alertAt.slice(11, 16);
  const day = alertAt.slice(0, 10) === at(0).slice(0, 10) ? "today" : "tomorrow";
  const alerts = service === "ambulance" ? [{
    service, at: alertAt, kpi, value: value(14), week_before: value(14) + 9, drop_pp: 9,
    causes: { weather: { now: "snow", before: "clear" } }, message_key: "live.alert",
    params: { service, hour, day, kpi, value: value(14), week_before: value(14) + 9, drop_pp: 9, cause: "weather", weather: "snow" },
    recommend: { service, mode: "move", k: 2, scenario: { time: alertAt, weather: "live" } },
  }] : [];
  return { view: { run_at: at(0), now: at(0), series: { [service]: series }, alerts }, alertAt, hour, day, dip: value(14) };
}

test("the now scenario: the 48-hour chart and the alert; its action recommends moves for that hour", async ({ page }) => {
  const recommend: Record<string, unknown>[] = [];
  let expected = liveView("ambulance");
  await page.route("**/api/v1/live?service=*", (r) => {
    const svc = new URL(r.request().url()).searchParams.get("service")!;
    const v = liveView(svc);
    if (svc === "ambulance") expected = v;
    return r.fulfill({ json: v.view });
  });
  await page.route("**/api/v1/processes/recommend/execution", async (r) => {
    recommend.push((r.request().postDataJSON() as { inputs: Record<string, unknown> }).inputs);
    await r.fulfill({ status: 201, json: { job_id: "rec", status: "running", progress: 0.1, data_version: "2026-12-11" } });
  });
  await page.route("**/api/v1/jobs/rec", (r) => r.fulfill({ json: { job_id: "rec", status: "running", progress: 0.3, data_version: "2026-12-11" } }));
  await page.goto("/");
  await idle(page);

  const block = page.getByTestId("live-block");
  await expect(block).toBeVisible();
  const alert = block.getByTestId("live-alert");
  await expect(alert).toHaveText(`Ambulance coverage at ${expected.hour} ${expected.day} drops to ${expected.dip.toFixed(1)}% (snow). Recommend moves`);
  await expect(alert).toHaveClass(/status-warning/);                                    // usability rule 4: the warning colour
  const chart = block.getByTestId("live-chart");
  await expect(chart).toContainText("Reached within 8 min");
  await expect(chart.getByTestId("live-past")).toHaveCount(1);
  await expect(chart.getByTestId("live-forecast")).toHaveCount(1);
  await expect(chart.getByTestId("live-forecast")).toHaveCSS("stroke-dasharray", "4px, 3px");   // forecast dashed
  await expect(chart.getByTestId("live-now")).toHaveCount(1);
  await expect(chart.getByTestId("live-alert-mark")).toHaveCount(1);
  // now sits in the middle of the 48 hours
  const mid = await chart.getByTestId("live-now").evaluate((l) => Number(l.getAttribute("x1")));
  expect(mid).toBeCloseTo(34 + (300 - 34 - 8) / 2, 0);
  // hover: crosshair and tooltip
  const hit = chart.getByTestId("live-hit");
  const box = (await hit.boundingBox())!;
  await page.mouse.move(box.x + box.width * (38 / 48), box.y + box.height / 2);    // 14 hours ahead
  await expect(chart.getByTestId("live-tip")).toContainText(`${expected.hour} ${expected.dip.toFixed(1)}% forecast`);
  await chart.locator("summary").click();
  await expect(chart.locator(".live-table tbody tr")).toHaveCount(49);              // a table view of the same values
  await chart.locator("summary").click();
  await page.mouse.move(box.x + box.width * (38 / 48), box.y + box.height / 2);
  await page.screenshot({ path: "../board/shots/P6-14/live.png" });

  // another service shows its own series, without the ambulance alert
  await page.getByTestId("view-dropdown").locator(".dropdown-button").click();
  await page.getByRole("option", { name: "Fire" }).click();
  await expect(chart).toContainText("Reached within 10 min");
  await expect(block.getByTestId("live-alert")).toHaveCount(0);
  await page.getByTestId("view-dropdown").locator(".dropdown-button").click();
  await page.getByRole("option", { name: "Ambulance" }).click();

  // rule 4: the action runs recommend in move mode for the alert's hour; the scenario is then no longer `now`
  await page.getByTestId("live-alert").getByRole("button", { name: "Recommend moves" }).click();
  await expect.poll(() => recommend.length).toBe(1);
  expect(recommend[0]).toMatchObject({ service: "ambulance", mode: "move", k: 2 });
  expect((recommend[0].scenario as { time: string }).time).toBe(expected.alertAt.slice(0, 16));
  await expect(page.getByTestId("recommend-form")).toBeVisible();
  await expect(page.getByTestId("live-block")).toHaveCount(0);
});

test("any change to now hides the live view", async ({ page }) => {
  await page.route("**/api/v1/live?service=*", (r) => r.fulfill({ json: liveView("ambulance").view }));
  await page.goto("/");
  await idle(page);
  await expect(page.getByTestId("live-block")).toBeVisible();
  await page.getByTestId("scenario-list").getByRole("button", { name: /Live weather/ }).click();
  await page.getByRole("radio", { name: "Snow" }).check();
  await expect(page.getByTestId("live-block")).toHaveCount(0);
  await page.getByRole("radio", { name: "Live weather" }).check();
  await expect(page.getByTestId("live-block")).toBeVisible();
});
