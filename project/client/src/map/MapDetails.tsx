import { useModel } from "../screens/model";
import { Glyph } from "../style/glyphs";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import maplibregl from "maplibre-gl";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import { runJob, runsApi } from "../run/runs";
import { useScenario } from "../scenario/ScenarioContext";
import { useStations } from "../scenario/StationsContext";
import { useWorks } from "../scenario/WorksContext";
import { useIncidents } from "../scenario/IncidentsContext";
import { useDistrict } from "../scenario/DistrictContext";
import { useMap, whenReady } from "./MapContext";
import { SERVICES, useMapView } from "./MapViewContext";
import { useMarkers } from "./markers";

type Point = [number, number];
type Info = { chance?: Record<string, number>; p90_s?: number; district: [string, string] | null; time_s: Record<string, number | null>;
  day: number; night: number; nodes?: number; free?: number };
type Place = { at: Point; changes: string[] };

export function MapDetails() {
  const map = useMap();
  const { t, i18n } = useTranslation();
  const { scenario } = useScenario();
  const { task, long } = useMapView();
  const revision = useModel()?.revision;
  const { selected: station, select, mode, setMode, stations, base } = useStations();
  const { picking } = useWorks();
  const inc = useIncidents();
  const district = useDistrict();
  const [place, setPlace] = useState<Place | null>(null);
  const [host, setHost] = useState<HTMLElement | null>(null);
  const popupRef = useRef<maplibregl.Popup | null>(null);
  const [info, setInfo] = useState<Info | "error" | null>(null);
  const editing = !!(mode || picking || inc.mode || district.mode);
  const at = editing ? undefined : station?.location ?? place?.at;
  useEffect(() => { setPlace(null); }, [task, station?.id, editing, inc.selected, district.selected]);
  useEffect(() => {
    if (!map || editing) return;
    const click = (e: maplibregl.MapMouseEvent) => {
      select(null);
      if (task === "district" && map.getLayer("district-squares") && map.queryRenderedFeatures(e.point, {layers:["district-squares"]}).length) return;
      if (station || place) { setPlace(null); return; }
      const ll: Point = [e.lngLat.lng, e.lngLat.lat];
      const nearby = (point: Point) => maplibregl.LngLat.convert(ll).distanceTo(maplibregl.LngLat.convert(point)) <= 75;
      const features = map.queryRenderedFeatures(e.point);
      const changes: string[] = [];
      if (features.some(f => f.layer.id === "district-squares")) changes.push("district");
      if (scenario.works.some(w => features.some(f => f.source === "streets" && f.id === w.segment))) changes.push("works");
      if (scenario.incidents.some(i => nearby(i.location))) changes.push("incident");
      if (stations.some(s => (s.moved || s.added || s.crewsChanged) && nearby(s.location)) ||
          scenario.stations.some(change => "id" in change && base?.some(b => b.id === change.id && nearby(b.location))))
        changes.push("station");
      if (features.some(f => f.source === "district-buildings" || f.source === "district-roads") && !changes.includes("district"))
        changes.push("district");
      setPlace({ at: ll, changes });
    };
    map.on("click", click);
    return () => { map.off("click", click); };
  }, [map, editing, select, station, place, scenario, stations, base, task]);

  useEffect(() => {
    if (!map || !at) return;
    const el = document.createElement("div");
    const popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 18, focusAfterOpen: false,
      className: "place-popup-pending" }).setLngLat(at).setDOMContent(el).addTo(map);
    popupRef.current = popup;
    setHost(el);
    const close = () => { setPlace(null); select(null); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") close(); };
    const outside = (e: PointerEvent) => {
      if (!(e.target as Element).closest(".maplibregl-popup,.map-canvas,.station-editor")) close();
    };
    document.addEventListener("keydown", esc);
    document.addEventListener("pointerdown", outside);
    return () => {
      document.removeEventListener("keydown", esc);
      document.removeEventListener("pointerdown", outside);
      popup.remove();
      popupRef.current = null;
      setHost(null);
    };
  }, [map, at, select]);
  // The card is laid out at its full size from the first render (placeholders until the reply), so MapLibre
  // can pick the side where it fits. Re-anchor once the content is in, before it is painted.
  useLayoutEffect(() => {
    const popup = popupRef.current;
    if (!popup || !host || !at) return;
    popup.setLngLat(at);
    popup.removeClassName("place-popup-pending");
  }, [host, at, info, station?.id, place?.changes]);
  useEffect(() => {
    if (!at) return;
    let gone = false;
    setInfo(null);
    runJob<Info>(runsApi, "inspect", { scenario, location: at, station: station?.id }, () => {}, () => gone, 150)
      .then(x => { if (!gone) setInfo(x); }).catch(() => { if (!gone) setInfo("error"); });
    return () => { gone = true; };
  }, [scenario, at, station?.id, revision]);
  if (!host || !at) return null;
  return createPortal(<div data-testid="place-popup" className="place-popup">
    <button className="link" aria-label={t("guide.close")} onClick={() => { select(null); setPlace(null); }}>×</button>
    <strong>{station ? station.name ?? t("service." + station.service) : t("guide.place")}</strong>
    {station && <div>{t("service." + station.service)} · {t("stations.crews")} {station.crews}</div>}
    {(() => {
      const ok = info && info !== "error" ? info : null;
      const wait = "…";
      return <div aria-busy={!ok}>
        <div className={info === "error" ? "error" : undefined}>
          {ok ? ok.district?.[i18n.language === "bg" ? 1 : 0] ?? "—" : info === "error" ? t("error.server") : t("guide.inspect")}</div>
        {SERVICES.map((key) => {
          const seconds = ok?.time_s[key];
          return <div key={key}>{t("service." + key)} · {!ok ? wait : seconds == null ?
            t("guide.unreachable") : t("map.minutes", { n: Math.round(seconds / 6) / 10 })}</div>;
        })}
        {ok?.chance && <div>{t("model.chance")} · {Math.round(ok.chance[long ? "ambulance_long" : "ambulance"] * 100)}%
          {" · "}P90 {t("map.minutes", { n: Math.round(Number(ok.p90_s) / 6) / 10 })}</div>}
        <div>{t("guide.people")} · {ok ? `${ok.night} / ${ok.day}` : wait}</div>
        {station ? <><div>{ok ? t("guide.free", { n: ok.free }) : t("guide.free", { n: wait })}</div>
          <div>{ok ? t("guide.nodes", { n: ok.nodes }) : t("guide.nodes", { n: wait })}</div>
          <button className="btn" onClick={() => document.getElementById("edit-station-crews")?.focus()}>{t("guide.editCrews")}</button>
          <button className="btn" onClick={() => setMode({ kind: "move", id: station.id })}>{t("guide.moveStation")}</button>
        </> : <div>{t("guide.changes")} · {place?.changes.map(k => t("actions." + k)).join(", ") || t("guide.none")}</div>}
      </div>;
    })()}
  </div>, host);
}

const OUTLINES_EVENT = "sct-outlines";
const outlinesKey = (view: string) => "sct.outlines." + view;
const readOutlines = (view: string) => (localStorage.getItem(outlinesKey(view)) ?? String(view === "streets")) === "true";

/** Street outlines for the current view, remembered per view (core/view/map rule 1). */
export function useOutlines(): [boolean, () => void] {
  const { view } = useMapView();
  const [, bump] = useState(0);
  useEffect(() => {
    const changed = () => bump((n) => n + 1);
    window.addEventListener(OUTLINES_EVENT, changed);
    return () => window.removeEventListener(OUTLINES_EVENT, changed);
  }, []);
  const value = readOutlines(view);
  const toggle = () => { localStorage.setItem(outlinesKey(view), String(!value)); window.dispatchEvent(new Event(OUTLINES_EVENT)); };
  return [value, toggle];
}

/** Shows or hides the outline layer; the toggle itself lives in the View dropdown. */
export function Outlines() {
  const map = useMap();
  const [value] = useOutlines();
  useEffect(() => {
    if (!map) return;
    let stale = false;
    whenReady(map, () => {
      if (!stale && map.getLayer("street-edges")) map.setLayoutProperty("street-edges", "visibility", value ? "visible" : "none");
    });
    return () => { stale = true; };
  }, [map, value]);
  return null;
}

export function OutlinesToggle() {
  const { t } = useTranslation();
  const [value, toggle] = useOutlines();
  return <label className="dropdown-extra"><Glyph name="streets" />{t("guide.outlines")}<input className="street-switch" type="checkbox" checked={value} onChange={toggle} /></label>;
}

type District = { properties: {name_en: string; name_bg: string}; geometry: {coordinates: Point[][][]} };
export function DistrictLabels({version}: {version?: string | null}) {
  const map = useMap();
  const { i18n } = useTranslation();
  const [labels, set] = useState<{key: string; at: Point}[]>([]);
  useEffect(() => {
    if (!map || !version) return;
    let gone = false;
    api<{features: District[]}>("GET", "/collections/districts/items?f=json&limit=30&data_version=" + encodeURIComponent(version))
      .then(({features}) => {
        if (gone) return;
        set(features.map(f => {
          const points = f.geometry.coordinates.flat(2);
          const bounds = new maplibregl.LngLatBounds();
          points.forEach(p => bounds.extend(p));
          return {key: i18n.language === "bg" ? f.properties.name_bg : f.properties.name_en, at: bounds.getCenter().toArray()};
        }));
      }).catch(() => {});
    return () => { gone = true; };
  }, [map, version, i18n.language]);
  const markers = useMarkers(map, labels, "district-label");
  useEffect(() => {
    if (!map) return;
    const update = () => map.getContainer().classList.toggle("show-districts", map.getZoom() >= 11 && map.getZoom() < 15);
    update();
    map.on("zoomend", update);
    return () => { map.off("zoomend", update); };
  }, [map]);
  return <>{labels.map(({key}) => {
    const el = markers.get(key)?.el;
    return el ? createPortal(key, el, key) : null;
  })}</>;
}
