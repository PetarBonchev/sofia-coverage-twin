import { useModel } from "../screens/model";
// scenarios/view: incidents on the map (rule 4: the ring motif) and the routes view (rules 1-3).
import { createContext, useContext, useLayoutEffect, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useMarkers } from "./markers";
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
  const key = JSON.stringify(scenario) + "|" + useModel()?.revision;
  useEffect(() => {
    if (view !== "routes") return;
    if (!scenario.incidents.length) { ++seq.current; setLoading(false); setResult(null); asked.current = ""; return; }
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

/** Incidents as the ring motif (rule 4), in every view; placing one is a mode a map click ends. */
export function IncidentLayer() {
  const map = useMap();
  const { t } = useTranslation();
  const { scenario } = useScenario();
  const inc = useIncidents();
  const items = scenario.incidents.map((x, i) => ({ key: String(i), at: x.location }));
  const markers = useMarkers(map, items, "incident-marker-host");
  useLayoutEffect(() => {
    if (!map) return;
    if (inc.mode === null) return;
    map.getCanvas().style.cursor = "crosshair";
    const click = (e: maplibregl.MapMouseEvent) => {
      if (inc.mode?.kind === "add" && inc.selected !== null) { inc.select(null); return; }   // a click first lets go of the open one
      inc.place([e.lngLat.lng, e.lngLat.lat]);
    };
    map.on("click", click);
    return () => { map.off("click", click); map.getCanvas().style.cursor = ""; };
  }, [map, inc.mode, inc]);
  return (
    <>
      {scenario.incidents.map((x, i) => {
        const el = markers.get(String(i))?.el;
        if (!el) return null;
        return createPortal(
          <button type="button" className={inc.selected === i ? "incident-marker selected" : "incident-marker"} data-incident={i} title={t("incidents.marker", { n: i + 1, ambulance: x.ambulance, fire: x.fire })}
            aria-label={t("incidents.marker", { n: i + 1, ambulance: x.ambulance, fire: x.fire })} aria-pressed={inc.selected === i}
            onClick={(e) => { e.stopPropagation(); if (inc.mode?.kind === "move") return; inc.select(inc.selected === i ? null : i); }}>
            <Rings size={30} count={3} />
          </button>, el, `inc-${i}`);
      })}
    </>
  );
}

/** `min` keeps an incident needing at least one crew (the server refuses one that needs none). */
function Need({ label, glyph, value, onChange, min = 0 }: { label: string; glyph: "ambulance" | "fire"; value: number; onChange: (n: number) => void; min?: number }) {
  const { t } = useTranslation();
  return (
    <div className="stepper" role="group" aria-label={label}>
      <Glyph name={glyph} size={12} />
      <button type="button" className="btn" aria-label={t("stations.less", { what: label })} disabled={value <= min}
        onClick={() => onChange(value - 1)}><Glyph name="minus" size={12} /></button>
      <output className="num" aria-label={label}>{value}</output>
      <button type="button" className="btn" aria-label={t("stations.more", { what: label })} disabled={value >= MAX_NEED}
        onClick={() => onChange(value + 1)}><Glyph name="plus" size={12} /></button>
    </div>
  );
}

/** The crews the next incident needs, always on show in the Incident task. */
export function IncidentDraft() {
  const { t } = useTranslation();
  const inc = useIncidents();
  const d = inc.draft;
  return (
    <div className="btn station-crews" data-testid="incident-draft">
      <Need label={t("incidents.ambulance")} glyph="ambulance" value={d.ambulance} min={d.fire ? 0 : 1} onChange={(n) => inc.setDraft({ ...d, ambulance: n })} />
      <Need label={t("incidents.fire")} glyph="fire" value={d.fire} min={d.ambulance ? 0 : 1} onChange={(n) => inc.setDraft({ ...d, fire: n })} />
    </div>
  );
}

export function IncidentEditor() {
  const { t } = useTranslation();
  const { scenario } = useScenario();
  const inc = useIncidents();
  const amb = t("incidents.ambulance"), fire = t("incidents.fire");
  const i = inc.selected;
  if (i === null) return null;
  const x = scenario.incidents[i];
  const moving = inc.mode?.kind === "move";
  return (
    <div className="station-editor box" role="dialog" aria-label={t("incidents.title", { n: i + 1 })} data-testid="incident-editor">
      <strong>{t("incidents.title", { n: i + 1 })}</strong>
      <Need label={amb} glyph="ambulance" value={x.ambulance} min={x.fire ? 0 : 1} onChange={(n) => inc.setNeeds(i, n, x.fire)} />
      <Need label={fire} glyph="fire" value={x.fire} min={x.ambulance ? 0 : 1} onChange={(n) => inc.setNeeds(i, x.ambulance, n)} />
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
    return whenReady(map, () => {
      const fleet = on && result ? result.dispatches.map(d => d.ambulance) : [];
      const reach = { type: "FeatureCollection" as const, features: fleet.flatMap(d => (d.perimeter ?? []).map(line => ({
        type: "Feature" as const, properties: {}, geometry: { type: "LineString" as const, coordinates: line }
      }))) };
      const starts = { type: "FeatureCollection" as const, features: fleet.flatMap(d => (d.positions ?? []).map(p => ({
        type: "Feature" as const, properties: { share: p.share, within: p.within },
        geometry: { type: "Point" as const, coordinates: p.location }
      }))) };
      for (const [id, collection] of [["reach", reach], ["starts", starts]] as const) {
        const source = map.getSource(id) as GeoJSONSource | undefined;
        if (source) source.setData(collection);
        else map.addSource(id, { type: "geojson", data: collection });
      }
      if (!map.getLayer("reach")) {
        map.addLayer({ id: "reach", type: "line", source: "reach", paint: {
          "line-color": ROUTE_COLOURS.ambulance, "line-width": 1.6, "line-dasharray": [3, 2] } });
        map.addLayer({ id: "starts", type: "circle", source: "starts", paint: {
          "circle-color": ["case", ["get", "within"], ROUTE_COLOURS.ambulance, ROUTE_COLOURS.fire],
          "circle-opacity": .35, "circle-radius": ["interpolate", ["linear"], ["get", "share"], 0, 3, .2, 10] } });
      }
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
  }, [map, routes, on, result]);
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

const minutes = (n: number | null) => n == null ? "—" : Math.round(n / 6) / 10;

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
      {result?.dispatches.map(({ incident, ambulance: a }) => a.chance != null && <div className="fleet-note" key={incident}>
        <strong>{t("service.ambulance")} · {t("model.chance")} {Math.round(100 * a.chance)}%</strong>
        <div>{t("model.medians", { first: minutes(a.first_arrival_s), full: minutes(a.full_arrival_s) })}</div>
        <div>{t("model.missing")} {Math.round(100 * (a.missing_chance ?? 0))}%</div>
        <small>{t("model.perimeter")}</small>
      </div>)}
      {missing > 0 && <span className="status-error">{t("routes.missing", { count: missing })}</span>}
    </div>
  );
}
