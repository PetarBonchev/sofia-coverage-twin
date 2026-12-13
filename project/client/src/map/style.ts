// Base map style (core/view/map rule 1). Streets, buildings and parks come from
// the tiles service (core/stack rule 5); a result later colours the streets by id.
import type { StyleSpecification, ExpressionSpecification } from "maplibre-gl";

export const MAP_COLOURS = {
  background: "#E9EFF3",
  water: "#8DC9ED",
  park: "#B9DDCB",
  streetEdge: "#172B42",
  streetEdgeOpacity: 0.38,
  // Reading (P5-03): before a result arrives streets have no time; they take the
  // 3D top tone, not white, because white means a white spot (core/view/time-scale rule 4).
  streetNoResult: "#F9FBFF",
  // Reading (P5-03): flat footprints use the 3D side tone and edge colour (rule 2);
  // the lighter side tone is too close to the background to be seen.
  buildingFill: "#CAD5E1",
  buildingEdge: "#53677F",
} as const;

// 3D view (rule 2). Starting values: tilt from street zoom 15 to 56°; 3 m per level;
// 1.5 levels when a building has neither `height` nor `building:levels`
// (as future-district/data uses for a missing floor count).
export const VIEW_3D = { zoom: 15, pitch: 56 };
export const LEVEL_HEIGHT_M = 3;
export const DEFAULT_LEVELS = 1.5;

export const COLOURS_3D = {
  top: "#F9FBFF", edge: "#53677F",
  trunk: "#786955", crown: "#96AA78",
} as const;

/** Building height in metres: OSM `height`, else levels × level height. */
export const buildingHeight = ["coalesce", ["get", "height_m"],
  ["*", ["coalesce", ["get", "levels"], DEFAULT_LEVELS], LEVEL_HEIGHT_M]] as unknown as ExpressionSpecification;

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
  // These vector tile schemas changed without a change of OSM version (streets: lighter far out, then no service roads far out); a new marker
  // also keeps a browser from using a tile it kept from before.
  const mark = source === "streets" ? "style=3" : source === "buildings" || source === "parks" ? "style=2" : "";
  const schema = mark ? (q ? "&" : "?") + mark : "";
  return `${base.replace(/\/$/, "")}/${source}/{z}/{x}/{y}${q}${schema}`;
}

export function baseStyle(tilesBase: string, dataVersion?: string | null): StyleSpecification {
  const src = (name: string) => ({ type: "vector" as const, tiles: [tileUrl(tilesBase, name, dataVersion)], minzoom: 0, maxzoom: 22 });
  return {
    version: 8,
    // street features carry the segment id as their feature id (ST_AsMVT), for colouring by id
    sources: { streets: src("streets"), buildings: src("buildings"), parks: src("parks"), trees: src("trees") },
    // Map-relative lighting keeps the shaded faces consistent as the camera moves.
    light: { anchor: "map", position: [1.5, 210, 40], intensity: 0.52, color: "#FFFFFF" },
    layers: [
      { id: "background", type: "background", paint: { "background-color": MAP_COLOURS.background } },
      { id: "parks", type: "fill", source: "parks", "source-layer": "parks", paint: { "fill-color": ["case", ["==", ["get", "kind"], "water"], MAP_COLOURS.water, MAP_COLOURS.park] } },
      {
        id: "buildings", type: "fill", source: "buildings", "source-layer": "buildings", minzoom: 13, maxzoom: VIEW_3D.zoom,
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
      {
        id: "building-edges", type: "line", source: "buildings", "source-layer": "buildings", minzoom: VIEW_3D.zoom,
        paint: { "line-color": COLOURS_3D.edge, "line-width": 2.4 },
      },
      {
        id: "buildings-3d", type: "fill-extrusion", source: "buildings", "source-layer": "buildings", minzoom: VIEW_3D.zoom,
        paint: {
          "fill-extrusion-color": COLOURS_3D.top, "fill-extrusion-height": buildingHeight, "fill-extrusion-base": 0,
          "fill-extrusion-opacity": 1, "fill-extrusion-vertical-gradient": true,
        },
      },
      {
        id: "roof-edges", type: "fill-extrusion", source: "buildings", "source-layer": "rims", minzoom: VIEW_3D.zoom,
        paint: { "fill-extrusion-color": COLOURS_3D.edge, "fill-extrusion-base": buildingHeight,
          "fill-extrusion-height": ["+", buildingHeight, 0.18] },
      },
      {
        id: "tree-trunks", type: "fill-extrusion", source: "trees", "source-layer": "trees", minzoom: VIEW_3D.zoom,
        filter: ["==", ["get", "part"], "trunk"],
        paint: { "fill-extrusion-color": COLOURS_3D.trunk, "fill-extrusion-base": ["get", "base_m"],
                 "fill-extrusion-height": ["get", "top_m"], "fill-extrusion-vertical-gradient": false },
      },
      {
        id: "tree-crowns", type: "fill-extrusion", source: "trees", "source-layer": "trees", minzoom: VIEW_3D.zoom,
        filter: ["==", ["get", "part"], "crown"],
        paint: { "fill-extrusion-color": COLOURS_3D.crown, "fill-extrusion-base": ["get", "base_m"],
                 "fill-extrusion-height": ["get", "top_m"], "fill-extrusion-vertical-gradient": false },
      },
    ],
  };
}

/** The pitch the map should have at a zoom (rule 2): tilted past VIEW_3D.zoom, flat below. */
export function pitchFor(zoom: number): number {
  return zoom >= VIEW_3D.zoom ? VIEW_3D.pitch : 0;
}
