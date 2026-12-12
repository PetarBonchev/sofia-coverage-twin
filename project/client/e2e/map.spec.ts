// P5-03 smoke test: the base map (core/view/map rule 1) from the tiles service (core/stack rule 5).
// Needs the tiles service with data: `docker compose up`, or SCT_TILES_URL for another one.
import { expect, test } from "@playwright/test";

type Probe = { style: { layers: { id: string; paint?: Record<string, unknown> }[] }; streets: number; buildings: number; parks: number; zoom: number };

async function probe(page: import("@playwright/test").Page): Promise<Probe> {
  return page.evaluate(() => {
    const m = (window as unknown as { __sctMap: import("maplibre-gl").Map }).__sctMap;
    const n = (src: string) => m.querySourceFeatures(src, { sourceLayer: src }).length;
    return { style: m.getStyle() as Probe["style"], streets: n("streets"), buildings: n("buildings"), parks: n("parks"), zoom: m.getZoom() };
  });
}

async function idle(page: import("@playwright/test").Page) {
  await page.waitForFunction(() => {
    const m = (window as unknown as { __sctMap?: import("maplibre-gl").Map }).__sctMap;
    if (!m) return false;
    try {
      return ["streets", "buildings", "parks"].every((s) => m.isSourceLoaded(s)) && m.areTilesLoaded() && !m.isMoving();
    } catch {
      return false;                                   // the style is not in yet
    }
  }, undefined, { timeout: 30_000 });
}

test("the flat map shows streets, buildings and parks in the spec's colours", async ({ page }) => {
  const asked = new Set<string>();
  const versions = new Set<string | null>();
  page.on("request", (r) => {
    const m = new URL(r.url()).pathname.match(/^\/tiles\/(streets|buildings|parks)\//);
    if (m) {
      asked.add(m[1]);
      versions.add(new URL(r.url()).searchParams.get("data_version"));
    }
  });
  await page.goto("/");
  await idle(page);
  let p = await probe(page);
  const paint = (id: string) => p.style.layers.find((l) => l.id === id)!.paint!;
  expect(paint("background")["background-color"]).toBe("#E3E0D9");
  expect(paint("parks")["fill-color"]).toBe("#D6DCC8");
  expect(paint("street-edges")["line-color"]).toBe("#24211D");
  expect(paint("street-edges")["line-opacity"]).toBe(0.38);
  expect(p.style.layers.map((l) => l.id)).toEqual(["background", "parks", "buildings", "street-edges", "streets"]);
  expect(p.streets).toBeGreaterThan(0);
  expect(p.parks).toBeGreaterThan(0);
  await page.screenshot({ path: "../board/shots/P5-03/city.png" });

  // the map controls zoom in; buildings appear from zoom 13
  await page.getByRole("button", { name: "Zoom in" }).click();
  await page.getByRole("button", { name: "Zoom in" }).click();
  await page.waitForFunction(() => (window as unknown as { __sctMap: import("maplibre-gl").Map }).__sctMap.getZoom() > 13.9);
  await idle(page);
  p = await probe(page);
  expect(p.zoom).toBeGreaterThan(13.9);
  expect(p.buildings).toBeGreaterThan(0);
  expect([...asked].sort()).toEqual(["buildings", "parks", "streets"]);
  expect(versions.size).toBe(1);                       // every tile names the same data version
  await page.screenshot({ path: "../board/shots/P5-03/zoomed.png" });

  await page.getByRole("button", { name: "Zoom out" }).click();
  await page.waitForFunction(() => (window as unknown as { __sctMap: import("maplibre-gl").Map }).__sctMap.getZoom() < 13.1);
});
