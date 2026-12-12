// core/view/map rule 1 and core/stack rule 5.
import { describe, expect, it } from "vitest";
import type { LineLayerSpecification } from "maplibre-gl";
import { baseStyle, EDGE_EXTRA_PX, MAP_COLOURS, ROAD_RANK, streetWidth, tileUrl } from "./style";

const style = baseStyle("/tiles");
const layer = (id: string) => style.layers.find((l) => l.id === id)!;

describe("base map style", () => {
  it("uses the spec's background and park colours", () => {
    expect(layer("background").paint).toEqual({ "background-color": "#E3E0D9" });
    expect((layer("parks").paint as Record<string, unknown>)["fill-color"]).toBe("#D6DCC8");
  });

  it("draws a thin dark edge under every street, slightly wider", () => {
    const ids = style.layers.map((l) => l.id);
    expect(ids.indexOf("street-edges")).toBeLessThan(ids.indexOf("streets"));
    const edge = layer("street-edges") as LineLayerSpecification;
    expect(edge.paint?.["line-color"]).toBe("#24211D");
    expect(edge.paint?.["line-opacity"]).toBe(0.38);
    expect(JSON.stringify(edge.paint?.["line-width"])).toContain(String(streetWidth(ROAD_RANK.primary)[1] + EDGE_EXTRA_PX));
  });

  it("makes main roads widest", () => {
    const w = (t: string) => streetWidth(ROAD_RANK[t])[1];
    expect(w("motorway")).toBeGreaterThan(w("primary"));
    expect(w("primary")).toBeGreaterThan(w("secondary"));
    expect(w("secondary")).toBeGreaterThan(w("residential"));
    expect(w("residential")).toBeGreaterThan(w("service"));
  });

  it("reads streets, buildings and parks from the tiles service", () => {
    expect(Object.keys(style.sources).sort()).toEqual(["buildings", "parks", "streets", "trees"]);
    expect((style.sources.streets as { tiles: string[] }).tiles).toEqual(["/tiles/streets/{z}/{x}/{y}"]);
    expect((style.sources.streets as { promoteId?: string }).promoteId).toBeUndefined();  // the tile's feature id is the street id
    expect(tileUrl("/tiles/", "buildings", "2026-12-07")).toBe("/tiles/buildings/{z}/{x}/{y}?data_version=2026-12-07");
  });

  it("does not draw streets white before a result (white is a white spot)", () => {
    expect(MAP_COLOURS.streetNoResult).not.toBe("#FFFFFF");
    expect(JSON.stringify((layer("streets") as LineLayerSpecification).paint?.["line-color"])).toContain("feature-state");
  });
});

describe("3D view (rule 2)", () => {
  it("tilts past the 3D zoom and lies flat below it", async () => {
    const { pitchFor, VIEW_3D } = await import("./style");
    expect(pitchFor(VIEW_3D.zoom - 0.01)).toBe(0);
    expect(pitchFor(VIEW_3D.zoom)).toBe(VIEW_3D.pitch);
    expect(VIEW_3D.pitch).toBeGreaterThan(0);
  });

  it("raises buildings to their height, else levels × level height", async () => {
    const { buildingHeight, LEVEL_HEIGHT_M, DEFAULT_LEVELS } = await import("./style");
    const { expression } = await import("@maplibre/maplibre-gl-style-spec");
    const e = expression.createExpression(buildingHeight);
    if (e.result !== "success") throw new Error("bad expression");
    const h = (properties: Record<string, unknown>) => e.value.evaluate({ zoom: 16 }, { properties, type: "Polygon" } as never);
    expect(h({ height_m: 24, levels: 3 })).toBe(24);
    expect(h({ levels: 8 })).toBe(8 * LEVEL_HEIGHT_M);
    expect(h({})).toBe(DEFAULT_LEVELS * LEVEL_HEIGHT_M);
  });

  it("draws flat-toned blocks above the streets, with ground edges and trees", async () => {
    const { COLOURS_3D } = await import("./style");
    const ids = style.layers.map((l) => l.id);
    expect(ids).toEqual(["background", "parks", "buildings", "street-edges", "streets", "building-edges", "buildings-3d",
      "tree-trunks", "tree-crowns"]);
    const b = layer("buildings-3d").paint as Record<string, unknown>;
    expect(b["fill-extrusion-color"]).toBe("#F6F2EA");
    expect(b["fill-extrusion-vertical-gradient"]).toBe(false);          // no gradient: flat tones
    expect((layer("building-edges").paint as Record<string, unknown>)["line-color"]).toBe(COLOURS_3D.edge);
    expect((layer("tree-trunks").paint as Record<string, unknown>)["fill-extrusion-color"]).toBe("#786955");
    expect((layer("tree-crowns").paint as Record<string, unknown>)["fill-extrusion-color"]).toBe("#96AA78");
    expect(Object.keys(style.sources)).toContain("trees");
  });
});
