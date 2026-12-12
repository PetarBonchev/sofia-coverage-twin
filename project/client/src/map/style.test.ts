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
    expect(Object.keys(style.sources).sort()).toEqual(["buildings", "parks", "streets"]);
    expect((style.sources.streets as { tiles: string[] }).tiles).toEqual(["/tiles/streets/{z}/{x}/{y}"]);
    expect((style.sources.streets as { promoteId?: string }).promoteId).toBe("id");  // coloured by street id later
    expect(tileUrl("/tiles/", "buildings", "2026-12-07")).toBe("/tiles/buildings/{z}/{x}/{y}?data_version=2026-12-07");
  });

  it("does not draw streets white before a result (white is a white spot)", () => {
    expect(MAP_COLOURS.streetNoResult).not.toBe("#FFFFFF");
    expect(JSON.stringify((layer("streets") as LineLayerSpecification).paint?.["line-color"])).toContain("feature-state");
  });
});
