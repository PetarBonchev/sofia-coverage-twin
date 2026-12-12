// scenarios/view: incidents on the map (rule 4: the ring motif) and the routes view (rules 1-3).
import { createContext, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import maplibregl, { type GeoJSONSource } from "maplibre-gl";
import { useTranslation } from "react-i18next";
import { runJob, runsApi } from "../run/runs";
import { Glyph } from "../style/glyphs";
import { Rings } from "../style/Rings";
import { useScenario } from "../scenario/ScenarioContext";
import { useIncidents } from "../scenario/IncidentsContext";
import { MAX_NEED } from "../scenario/incidents";
import { timeMap } from "../ui/format";
import { useMap, whenReady } from "./MapContext";
import { useMapView } from "./MapViewContext";
import { drawnRoutes, halfway, LABEL_AT, ROUTE_COLOURS, type DispatchResult } from "./routes";

type Ctx = { result: DispatchResult | null; all: boolean; setAll: (b: boolean) => void; loading: boolean };
const DispatchCtx = createContext<Ctx | null>(null);
export const useDispatch = () => {
  const c = useContext(DispatchCtx);
  if (!c) throw new Error("useDispatch outside DispatchProvider");
  return c;
};

/** Runs the dispatch job for the scenario while the routes view is on and there are incidents. */
export function DispatchProvider({ children, api = runsApi, pollMs = 400 }: { children: ReactNode; api?: typeof runsApi; pollMs?: number }) {
  const { view } = useMapView();
  const { scenario } = useScenario();
  const [result, setResult] = useState<DispatchResult | null>(null);
  const [all, setAll] = useState(false);
  const [loading, setLoading] = useState(false);
  const seq = useRef(0);
  const asked = useRef("");
  const key = JSON.stringify(scenario);
  useEffect(() => {
    if (view !== "routes") return;
    if (!scenario.incidents.length) { setResult(null); asked.current = ""; return; }
    if (asked.current === key) return;
    asked.current = key;
    const mine = ++seq.current;
    setLoading(true);
    runJob<DispatchResult>(api, "dispatch", { scenario }, () => {}, () => mine !== seq.current, pollMs)
      .then((r) => { if (r && mine === seq.current) setResult(r); })
      .catch(() => { if (mine === seq.current) asked.current = ""; })
      .finally(() => { if (mine === seq.current) setLoading(false); });
  }, [view, key, scenario, api, pollMs]);
  const ctx = useMemo(() => ({ result, all, setAll, loading }), [result, all, loading]);
  return <DispatchCtx.Provider value={ctx}>{children}</DispatchCtx.Provider>;
}

function useMarkers(map: maplibregl.Map | null, items: { key: string; at: [number, number] }[], cls: string) {
  const markers = useRef(new Map<string, { m: maplibregl.Marker; el: HTMLDivElement }>());
  const [, rerender] = useState(0);
  const sig = items.map((x) => `${x.key}@${x.at.join(",")}`).join("|");
  useEffect(() => {
    if (!map) return;
    const have = markers.current;
    const want = new Set(items.map((x) => x.key));
    for (const [k, { m }] of have) if (!want.has(k)) { m.remove(); have.delete(k); }
    for (const x of items) {
      const got = have.get(x.key);
      if (got) got.m.setLngLat(x.at);
      else {
        const el = document.createElement("div");
        el.className = cls;
        have.set(x.key, { m: new maplibregl.Marker({ element: el }).setLngLat(x.at).addTo(map), el });
      }
    }
    rerender((n) => n + 1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, sig, cls]);
  useEffect(() => () => { for (const { m } of markers.current.values()) m.remove(); markers.current.clear(); }, []);
  return markers.current;
}

/** Incidents as the ring motif (rule 4), in every view; placing one is a mode a map click ends. */
export function IncidentLayer() {
  const map = useMap();
  const { t } = useTranslation();
  const { scenario } = useScenario();
  const inc = useIncidents();
  const items = scenario.incidents.map((x, i) => ({ key: String(i), at: x.location }));
  const markers = useMarkers(map, items, "incident-marker-host");
  useEffect(() => {
    if (!map) return;
    const placing = inc.mode !== null;
    map.getCanvas().style.cursor = placing ? "crosshair" : map.getCanvas().style.cursor;
    if (!placing) return;
    const click = (e: maplibregl.MapMouseEvent) => inc.place([e.lngLat.lng, e.lngLat.lat]);
    map.on("click", click);
    return () => { map.off("click", click); map.getCanvas().style.cursor = ""; };
  }, [map, inc.mode, inc]);
  return (
    <>
      {scenario.incidents.map((x, i) => {
        const el = markers.get(String(i))?.el;
        if (!el) return null;
        return createPortal(
          <button type="button" className={inc.selected === i ? "incident-marker selected" : "incident-marker"} data-incident={i}
            aria-label={t("incidents.marker", { n: i + 1, ambulance: x.ambulance, fire: x.fire })} aria-pressed={inc.selected === i}
            onClick={(e) => { e.stopPropagation(); if (inc.mode) return; inc.select(inc.selected === i ? null : i); }}>
            <Rings size={30} count={3} />
          </button>, el, `inc-${i}`);
      })}
    </>
  );
}

function Need({ label, glyph, value, onChange }: { label: string; glyph: "ambulance" | "fire"; value: number; onChange: (n: number) => void }) {
  const { t } = useTranslation();
  return (
    <div className="stepper" role="group" aria-label={label}>
      <Glyph name={glyph} size={12} />
      <button type="button" className="btn" aria-label={t("stations.less", { what: label })} disabled={value <= 0}
        onClick={() => onChange(value - 1)}><Glyph name="minus" size={12} /></button>
      <output className="num" aria-label={label}>{value}</output>
      <button type="button" className="btn" aria-label={t("stations.more", { what: label })} disabled={value >= MAX_NEED}
        onClick={() => onChange(value + 1)}><Glyph name="plus" size={12} /></button>
    </div>
  );
}

export function IncidentEditor() {
  const { t } = useTranslation();
  const { scenario } = useScenario();
  const inc = useIncidents();
  const amb = t("incidents.ambulance"), fire = t("incidents.fire");
  if (inc.mode?.kind === "add") {
    const m = inc.mode;
    return (
      <div className="station-editor box" role="dialog" aria-label={t("incidents.new")} data-testid="incident-editor">
        <strong>{t("incidents.new")}</strong>
        <Need label={amb} glyph="ambulance" value={m.ambulance} onChange={(n) => inc.setMode({ ...m, ambulance: n })} />
        <Need label={fire} glyph="fire" value={m.fire} onChange={(n) => inc.setMode({ ...m, fire: n })} />
        <button type="button" className="btn" onClick={inc.cancel}>{t("ui.cancel")}</button>
      </div>
    );
  }
  const i = inc.selected;
  if (i === null) return null;
  const x = scenario.incidents[i];
  const moving = inc.mode?.kind === "move";
  return (
    <div className="station-editor box" role="dialog" aria-label={t("incidents.title", { n: i + 1 })} data-testid="incident-editor">
      <strong>{t("incidents.title", { n: i + 1 })}</strong>
      <Need label={amb} glyph="ambulance" value={x.ambulance} onChange={(n) => inc.setNeeds(i, n, x.fire)} />
      <Need label={fire} glyph="fire" value={x.fire} onChange={(n) => inc.setNeeds(i, x.ambulance, n)} />
      <button type="button" className={moving ? "btn on" : "btn"} aria-pressed={moving}
        onClick={() => inc.setMode(moving ? null : { kind: "move", index: i })}>{t("stations.move")}</button>
      <button type="button" className="btn" onClick={() => inc.remove(i)}>{t("stations.remove")}</button>
      <button type="button" className="btn btn-plain" aria-label={t("incidents.close")} onClick={() => { inc.cancel(); inc.select(null); }}>
        <Glyph name="close" size={12} /></button>
    </div>
  );
}

/** Rules 1-3: routes in their service's colour with a thin white edge; faded for other stations; labels. */
export function RoutesLayer() {
  const map = useMap();
  const { t, i18n } = useTranslation();
  const lang = i18n.language === "bg" ? "bg" : "en";
  const { view } = useMapView();
  const { result, all } = useDispatch();
  const on = view === "routes";
  const routes = useMemo(() => (result && on ? drawnRoutes(result, all) : []), [result, all, on]);
  useEffect(() => {
    if (!map) return;
    whenReady(map, () => {
      const data = { type: "FeatureCollection" as const, features: routes.map((r) => ({ type: "Feature" as const,
        properties: { colour: ROUTE_COLOURS[r.service], faded: r.faded }, geometry: { type: "LineString" as const, coordinates: r.line } })) };
      const src = map.getSource("routes") as GeoJSONSource | undefined;
      if (src) src.setData(data);
      else {
        map.addSource("routes", { type: "geojson", data });
        const width = ["interpolate", ["linear"], ["zoom"], 11, 3, 16, 7] as never;
        map.addLayer({ id: "routes-edge", type: "line", source: "routes", layout: { "line-cap": "round", "line-join": "round" },
          paint: { "line-color": "#FFFFFF", "line-width": ["interpolate", ["linear"], ["zoom"], 11, 5, 16, 10] as never,
            "line-opacity": ["case", ["get", "faded"], 0.35, 1] as never } });
        map.addLayer({ id: "routes", type: "line", source: "routes", layout: { "line-cap": "round", "line-join": "round" },
          paint: { "line-color": ["get", "colour"] as never, "line-width": width, "line-opacity": ["case", ["get", "faded"], 0.35, 1] as never } });
      }
      (window as unknown as { __sctRoutes?: string }).__sctRoutes = routes.map((r) => `${r.station}${r.faded ? "~" : ""}`).join(",");
    });
  }, [map, routes]);
  const labels = routes.map((r) => ({ key: r.key, at: halfway(r.line, LABEL_AT[r.service]) }));
  const markers = useMarkers(map, labels, "route-label-host");
  return (
    <>
      {routes.map((r) => {
        const el = markers.get(r.key)?.el;
        if (!el) return null;
        const time = timeMap(r.time_s, lang);
        return createPortal(
          <span className={r.faded ? "route-label faded" : "route-label"} style={{ borderColor: ROUTE_COLOURS[r.service] }} data-route={r.key}>
            {r.crews !== null ? t("routes.label", { count: r.crews, time }) : time}
          </span>, el, r.key);
      })}
    </>
  );
}

/** The top-right box of the routes view: all stations on or off (rule 2) and the legend (usability rule 14). */
export function RoutesBox() {
  const { t } = useTranslation();
  const { all, setAll, result } = useDispatch();
  const missing = result?.dispatches.reduce((n, d) => n + d.ambulance.missing + d.fire.missing, 0) ?? 0;
  return (
    <div className="routes-box box" data-testid="routes-box">
      <label className="check"><input type="checkbox" checked={all} onChange={(e) => setAll(e.target.checked)} /> {t("routes.all")}</label>
      {(["ambulance", "fire"] as const).map((svc) => (
        <span key={svc} className="route-key"><i style={{ background: ROUTE_COLOURS[svc] }} /> {t(`service.${svc}`)}</span>
      ))}
      {missing > 0 && <span className="status-error">{t("routes.missing", { count: missing })}</span>}
    </div>
  );
}
