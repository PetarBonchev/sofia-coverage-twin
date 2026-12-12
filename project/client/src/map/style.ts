// Base map style (core/view/map rule 1). Streets, buildings and parks come from
// the tiles service (core/stack rule 5); a result later colours the streets by id.
import type { StyleSpecification, ExpressionSpecification } from "maplibre-gl";

export const MAP_COLOURS = {
  background: "#E3E0D9",
  park: "#D6DCC8",
  streetEdge: "#24211D",
  streetEdgeOpacity: 0.38,
  // Reading (P5-03): before a result arrives streets have no time; they take the
  // 3D top tone, not white, because white means a white spot (core/view/time-scale rule 4).
  streetNoResult: "#F6F2EA",
  // Reading (P5-03): flat footprints use the 3D side tone and edge colour (rule 2);
  // the lighter side tone is too close to the background to be seen.
  buildingFill: "#D4CDC1",
  buildingEdge: "#968E82",
} as const;

export const SOFIA = { center: [23.3219, 42.6977] as [number, number], zoom: 12 };

// Road class → rank; widths grow with it (rule 1: main roads widest).
export const ROAD_RANK: Record<string, number> = {
  motorway: 5, trunk: 5, primary: 4, secondary: 3, tertiary: 2,
  motorway_link: 2, trunk_link: 2, primary_link: 2, secondary_link: 1.5, tertiary_link: 1.5,
  residential: 1, unclassified: 1, living_street: 0.7, service: 0.5,
};

/** Street width in px at zoom 10 and 16 for a rank. */
export function streetWidth(rank: number): [number, number] {
  return [0.4 + rank * 0.25, 1.5 + rank * 2];
}

/** The edge is slightly wider than the street (rule 1). */
export const EDGE_EXTRA_PX = 1.5;

function byRank(at: 0 | 1, extra = 0): ExpressionSpecification {
  const cases: (string | number)[] = [];
  for (const [type, rank] of Object.entries(ROAD_RANK)) cases.push(type, streetWidth(rank)[at] + extra);
  return ["match", ["get", "road_type"], ...cases, streetWidth(1)[at] + extra] as unknown as ExpressionSpecification;
}

export function width(extra = 0): ExpressionSpecification {
  return ["interpolate", ["exponential", 1.6], ["zoom"], 10, byRank(0, extra), 16, byRank(1, extra)];
}

export function tileUrl(base: string, source: string, dataVersion?: string | null): string {
  const q = dataVersion ? `?data_version=${encodeURIComponent(dataVersion)}` : "";
  return `${base.replace(/\/$/, "")}/${source}/{z}/{x}/{y}${q}`;
}

export function baseStyle(tilesBase: string, dataVersion?: string | null): StyleSpecification {
  const src = (name: string) => ({ type: "vector" as const, tiles: [tileUrl(tilesBase, name, dataVersion)], minzoom: 0, maxzoom: 22 });
  return {
    version: 8,
    sources: { streets: { ...src("streets"), promoteId: "id" }, buildings: src("buildings"), parks: src("parks") },
    layers: [
      { id: "background", type: "background", paint: { "background-color": MAP_COLOURS.background } },
      { id: "parks", type: "fill", source: "parks", "source-layer": "parks", paint: { "fill-color": MAP_COLOURS.park } },
      {
        id: "buildings", type: "fill", source: "buildings", "source-layer": "buildings", minzoom: 13,
        paint: { "fill-color": MAP_COLOURS.buildingFill, "fill-outline-color": MAP_COLOURS.buildingEdge },
      },
      {
        id: "street-edges", type: "line", source: "streets", "source-layer": "streets",
        layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": MAP_COLOURS.streetEdge, "line-opacity": MAP_COLOURS.streetEdgeOpacity, "line-width": width(EDGE_EXTRA_PX) },
      },
      {
        id: "streets", type: "line", source: "streets", "source-layer": "streets",
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          // P6-01 sets feature-state `colour` from the street times
          "line-color": ["coalesce", ["feature-state", "colour"], MAP_COLOURS.streetNoResult] as unknown as ExpressionSpecification,
          "line-width": width(),
        },
      },
    ],
  };
}
