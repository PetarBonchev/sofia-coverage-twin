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
      return ["streets", "buildings", "parks", "trees"].every((s) => m.isSourceLoaded(s)) && m.areTilesLoaded() && !m.isMoving();
    } catch {
      return false;                                   // the style is not in yet
    }
  }, undefined, { timeout: 30_000 });
}

test("the flat map shows streets, buildings and parks in the spec's colours", async ({ page }) => {
  const asked = new Set<string>();
  const versions = new Set<string | null>();
  page.on("request", (r) => {
    const m = new URL(r.url()).pathname.match(/^\/tiles\/(streets|buildings|parks|trees)\//);
    if (m) {
      asked.add(m[1]);
      versions.add(new URL(r.url()).searchParams.get("data_version"));
    }
  });
  await page.goto("/");
  await idle(page);
  let p = await probe(page);
  const paint = (id: string) => p.style.layers.find((l) => l.id === id)!.paint!;
  expect(paint("background")["background-color"]).toBe("#E9EFF3");
  expect(paint("parks")["fill-color"]).toContain("#B9DDCB");
  expect(paint("street-edges")["line-color"]).toBe("#172B42");
  expect(paint("street-edges")["line-opacity"]).toBe(0.38);
  expect(p.style.layers.map((l) => l.id).slice(0, 5)).toEqual(["background", "parks", "buildings", "street-edges", "streets"]);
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
  expect([...asked].filter((x) => x !== "trees").sort()).toEqual(["buildings", "parks", "streets"]);
  expect(versions.size).toBe(1);                       // every tile names the same data version
  await page.screenshot({ path: "../board/shots/P5-03/zoomed.png" });

  await page.getByRole("button", { name: "Zoom out" }).click();
  await page.waitForFunction(() => (window as unknown as { __sctMap: import("maplibre-gl").Map }).__sctMap.getZoom() < 13.1);
});

test("zooming past the 3D level tilts the map and raises buildings and trees; zooming out lays it flat", async ({ page }) => {
  await page.goto("/");
  await idle(page);
  const view = () => page.evaluate(() => {
    const m = (window as unknown as { __sctMap: import("maplibre-gl").Map }).__sctMap;
    return { pitch: m.getPitch(), zoom: m.getZoom(),
      blocks: m.queryRenderedFeatures({ layers: ["buildings-3d"] }).length,
      trees: m.queryRenderedFeatures({ layers: ["tree-crowns"] }).length };
  });
  expect((await view()).pitch).toBe(0);
  // the centre of Sofia at street zoom (around the Largo)
  await page.evaluate(() => (window as unknown as { __sctMap: import("maplibre-gl").Map }).__sctMap
    .jumpTo({ center: [23.3225, 42.6965], zoom: 16.2 }));
  await page.evaluate(() => (window as unknown as { __sctMap: import("maplibre-gl").Map }).__sctMap.fire("zoomend"));
  await page.waitForFunction(() => (window as unknown as { __sctMap: import("maplibre-gl").Map }).__sctMap.getPitch() > 49);
  await idle(page);
  const v = await view();
  expect(v.pitch).toBeCloseTo(56, 0);
  expect(v.blocks).toBeGreaterThan(0);
  expect(v.trees).toBeGreaterThan(0);
  await page.screenshot({ path: "../board/shots/P5-04/3d.png" });

  await page.evaluate(() => (window as unknown as { __sctMap: import("maplibre-gl").Map }).__sctMap.zoomTo(13, { duration: 0 }));
  await page.waitForFunction(() => (window as unknown as { __sctMap: import("maplibre-gl").Map }).__sctMap.getPitch() === 0);
});
