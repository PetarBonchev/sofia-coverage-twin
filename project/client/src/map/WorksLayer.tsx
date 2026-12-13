// Works on the map: picking streets, drawing marked ones, and the works editor.
import { useEffect } from "react";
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
    whenReady(map, () => {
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
          const filter = ["in", ["id"], ["literal", ids(list, state, suffix === "both")]] as never;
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
  useEffect(() => {
    if (!map) return;
    map.getCanvas().style.cursor = w.picking ? "crosshair" : "";
    if (!w.picking) return;
    const click = (e: MapMouseEvent) => {
      const box: [[number, number], [number, number]] = [[e.point.x - 6, e.point.y - 6], [e.point.x + 6, e.point.y + 6]];
      const feats = map.queryRenderedFeatures(box, { layers: ["streets"] }).map(toSegment).filter((s): s is Segment => s !== null);
      if (!feats.length) return;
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
    return () => { map.off("click", click); };
  }, [map, w.picking, w]);
  return null;
}

/** The legend of the works colours (usability rule 14), shown while there are works. */
export function WorksLegend() {
  const { t } = useTranslation();
  const { scenario } = useScenario();
  if (!scenario.works.length) return null;
  return (
    <div className="works-legend box" data-testid="works-legend">
      {(["full", "partial"] as const).map((s) => (
        <span key={s}><i style={{ borderColor: WORKS_COLOURS[s] }} /> {t(`works.${s}`)}</span>
      ))}
    </div>
  );
}

export function WorksEditor() {
  const { t } = useTranslation();
  const { scenario } = useScenario();
  const w = useWorks();
  const i = w.selected;
  useEffect(() => {
    if (i === null) return;
    const id = scenario.works[i]?.segment;
    if (id === undefined || w.segments[id]) return;
    loadSegment(id).then(([s, r]) => w.remember(r ? [s, r] : [s])).catch(() => {});
  }, [i, scenario.works, w]);
  if (i === null) return null;
  const x = scenario.works[i];
  const seg = w.segments[x.segment];
  const rev = seg ? Object.values(w.segments).find((o) => o.from === seg.to && o.to === seg.from) ?? null : null;
  const dirs: { key: string; label: string; on: boolean; set: () => void }[] = [
    { key: "both", label: t("works.both"), on: x.direction === "both", set: () => w.setDirection(i, "both", x.segment) },
  ];
  for (const s of [seg, rev]) if (s) dirs.push({ key: String(s.id), label: t("works.heading", { to: t(`compass.${heading(s.coords)}`) }),
    on: x.direction === "one" && x.segment === s.id, set: () => w.setDirection(i, "one", s.id) });
  return (
    <div className="station-editor box" role="dialog" aria-label={t("works.title")} data-testid="works-editor">
      <strong><Glyph name="works" size={12} /> {t("works.segment", { id: x.segment })}</strong>
      <div className="segmented" role="radiogroup" aria-label={t("works.state")}>
        {(["partial", "full"] as const).map((s) => (
          <button key={s} type="button" role="radio" aria-checked={x.state === s} className={x.state === s ? "on" : ""}
            onClick={() => w.setState(i, s)}>{t(`works.${s}`)}</button>
        ))}
      </div>
      <div className="segmented" role="radiogroup" aria-label={t("works.direction")}>
        {dirs.map((d) => (
          <button key={d.key} type="button" role="radio" aria-checked={d.on} className={d.on ? "on" : ""} onClick={d.set}>{d.label}</button>
        ))}
      </div>
      <button type="button" className="btn" onClick={() => w.remove(i)}>{t("works.remove")}</button>
      <button type="button" className="btn btn-plain" aria-label={t("works.close")} onClick={() => w.select(null)}><Glyph name="close" size={12} /></button>
    </div>
  );
}
