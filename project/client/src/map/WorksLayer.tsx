// Works on the map: picking streets, drawing marked ones, and the works editor.
import { useLayoutEffect, useEffect } from "react";
import type { GeoJSONFeature, MapMouseEvent } from "maplibre-gl";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import { Glyph } from "../style/glyphs";
import { useScenario } from "../scenario/ScenarioContext";
import { useWorks } from "../scenario/WorksContext";
import { heading, type Segment } from "../scenario/works";
import { useMap, whenReady } from "./MapContext";

import { colors } from "../style/tokens";

export const WORKS_COLOURS = { full: colors.error, partial: colors.warning };    // status error and warning (core/view/style)

const toSegment = (f: GeoJSONFeature): Segment | null => {
  const g = f.geometry;
  const coords = g.type === "LineString" ? g.coordinates : g.type === "MultiLineString" ? g.coordinates.flat() : null;
  if (!coords || f.id === undefined) return null;
  return { id: Number(f.id), from: Number(f.properties.from_node), to: Number(f.properties.to_node),
    coords: coords as [number, number][], road_type: f.properties.road_type };
};

type Feature = { id: number; geometry: { coordinates: [number, number][] }; properties: { from_node: number; to_node: number; road_type: string } };
const fromApi = (f: Feature): Segment => ({ id: Number(f.id), from: f.properties.from_node, to: f.properties.to_node,
  coords: f.geometry.coordinates, road_type: f.properties.road_type });

/** A segment and its other direction, from the API (for works whose streets are not on screen). */
export async function loadSegment(id: number): Promise<[Segment, Segment | null]> {
  const seg = fromApi(await api<Feature>("GET", `/collections/streets/items/${id}?f=json`));
  const r = await api<{ features: Feature[] }>("GET", `/collections/streets/items?f=json&from_node=${seg.to}&to_node=${seg.from}&limit=1`);
  return [seg, r.features[0] ? fromApi(r.features[0]) : null];
}

type Pt = { x: number; y: number };
/** Distance in pixels from p to the line piece a–b. */
export function toLine(p: Pt, a: Pt, b: Pt): number {
  const dx = b.x - a.x, dy = b.y - a.y;
  const len = dx * dx + dy * dy;
  const t = len ? Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.y - a.y) * dy) / len)) : 0;
  return Math.hypot(p.x - (a.x + t * dx), p.y - (a.y + t * dy));
}

export function WorksLayer() {
  const map = useMap();
  const { scenario } = useScenario();
  const w = useWorks();

  // draw the marked streets over the street lines; one direction is drawn on its side
  useEffect(() => {
    if (!map) return;
    return whenReady(map, () => {
      const both = scenario.works.filter((x) => x.direction === "both");
      const one = scenario.works.filter((x) => x.direction === "one");
      const ids = (xs: typeof both, state: string, reverseToo: boolean) => {
        const out: number[] = [];
        for (const x of xs) if (x.state === state) {
          out.push(x.segment);
          const s = w.segments[x.segment];
          const r = s && Object.values(w.segments).find((o) => o.from === s.to && o.to === s.from);
          if (reverseToo && r) out.push(r.id);
        }
        return out;
      };
      for (const state of ["full", "partial"] as const) {
        for (const [suffix, list, offset] of [["both", both, 0], ["one", one, 3]] as const) {
          const id = `works-${state}-${suffix}`;
          const want = ids(list, state, suffix === "both");
          // a layer only while it has streets: each one goes over every street of every tile it is given
          if (!want.length) { if (map.getLayer(id)) map.removeLayer(id); continue; }
          const filter = ["in", ["id"], ["literal", want]] as never;
          if (!map.getLayer(id)) {
            map.addLayer({ id, type: "line", source: "streets", "source-layer": "streets", filter,
              layout: { "line-cap": "butt" },
              paint: { "line-color": WORKS_COLOURS[state], "line-width": ["interpolate", ["linear"], ["zoom"], 12, 3, 16, 6],
                "line-dasharray": [1.2, 0.8], "line-offset": offset } });
          } else map.setFilter(id, filter);
        }
      }
    });
  }, [map, scenario.works, w.segments]);

  // picking: a click marks the street under it
  useLayoutEffect(() => {
    if (!map) return;
    if (!w.picking) return;
    map.getCanvas().style.cursor = "crosshair";
    const click = (e: MapMouseEvent) => {
      // far out the street tiles carry no end nodes and a click is too coarse: go in to street level first
      if (map.getZoom() <= 12) { map.easeTo({ center: e.lngLat, zoom: 15, duration: 450 }); return; }
      const box: [[number, number], [number, number]] = [[e.point.x - 6, e.point.y - 6], [e.point.x + 6, e.point.y + 6]];
      const feats = map.queryRenderedFeatures(box, { layers: ["streets"] }).map(toSegment).filter((s): s is Segment => s !== null);
      if (!feats.length) { w.select(null); return; }       // off the streets: let go of the chosen works
      // the street whose line passes closest to the click
      const dist = (sg: Segment) => {
        let best = Infinity;
        const pts = sg.coords.map((c) => map.project(c));
        for (let k = 1; k < pts.length; k++) best = Math.min(best, toLine(e.point, pts[k - 1], pts[k]));
        return best;
      };
      const seg = feats.reduce((a, b) => (dist(b) < dist(a) ? b : a));
      const reverse = feats.find((f) => f.from === seg.to && f.to === seg.from)
        ?? map.querySourceFeatures("streets", { sourceLayer: "streets", filter: ["all", ["==", ["get", "from_node"], seg.to], ["==", ["get", "to_node"], seg.from]] })
          .map(toSegment).find((s): s is Segment => s !== null) ?? null;
      w.pick(seg, reverse);
    };
    map.on("click", click);
    return () => { map.off("click", click); map.getCanvas().style.cursor = ""; };
  }, [map, w.picking, w]);
  return null;
}

/** The legend of the works colours (usability rule 14), shown while there are works: only the kinds there are. */
export function WorksLegend() {
  const { t } = useTranslation();
  const { scenario } = useScenario();
  if (!scenario.works.length) return null;
  return (
    <div className="legend-row" data-testid="works-legend">
      {(["full", "partial"] as const).filter((s) => scenario.works.some((x) => x.state === s)).map((s) => (
        <span key={s}><i className="line" style={{ borderColor: WORKS_COLOURS[s] }} /> {t(`works.${s}`)}</span>
      ))}
    </div>
  );
}

/** The two works options in the action bar. Each click moves to the next value. They set the next works
 * and edit the chosen ones (just placed, or picked from the list). */
export function WorksOptions() {
  const { t } = useTranslation();
  const { scenario } = useScenario();
  const w = useWorks();
  const i = w.selected;
  const x = i === null ? null : scenario.works[i] ?? null;
  useEffect(() => {
    if (!x || w.segments[x.segment]) return;
    loadSegment(x.segment).then(([s, r]) => w.remember(r ? [s, r] : [s])).catch(() => {});
  }, [x, w]);
  const state = x ? x.state : w.draft.state;
  const nextState = state === "full" ? "partial" : "full";
  // directions in a fixed order (both, then the two one-way segments by id), so the cycle reaches every one
  const seg = x ? w.segments[x.segment] : undefined;
  const rev = seg ? Object.values(w.segments).find((o) => o.from === seg.to && o.to === seg.from) : undefined;
  const ways = [seg, rev].filter((o): o is Segment => !!o).sort((a, b) => a.id - b.id);
  const dirs: { label: string; direction: "both" | "one"; id?: number }[] = [{ label: t("works.both"), direction: "both" },
    ...(x ? ways.map((o) => ({ label: t("works.heading", { to: t(`compass.${heading(o.coords)}`) }), direction: "one" as const, id: o.id }))
      : [{ label: t("works.one_way"), direction: "one" as const }])];
  const at = x ? (x.direction === "both" ? 0 : Math.max(0, dirs.findIndex((d) => d.id === x.segment))) : (w.draft.direction === "both" ? 0 : 1);
  const next = dirs[(at + 1) % dirs.length];
  return (
    <>
      <button type="button" className="btn" aria-label={`${t("works.state")}: ${t(`works.${state}`)}`} data-testid="works-state"
        onClick={() => { w.setDraft({ ...w.draft, state: nextState }); if (i !== null) w.setState(i, nextState); }}>
        <Glyph name="works" /> <span className="btn-label">{t(`works.${state}`)}</span>
      </button>
      <button type="button" className="btn" aria-label={`${t("works.direction")}: ${dirs[at].label}`} data-testid="works-direction"
        disabled={dirs.length < 2}
        onClick={() => { w.setDraft({ ...w.draft, direction: next.direction }); if (i !== null && x) w.setDirection(i, next.direction, next.id ?? x.segment); }}>
        <Glyph name="routes" /> <span className="btn-label">{dirs[at].label}</span>
      </button>
    </>
  );
}
