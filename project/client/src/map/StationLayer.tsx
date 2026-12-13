// Stations on the map (core/view/map rule 3: visible in every view) and the station editor.
import { useLayoutEffect, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import maplibregl from "maplibre-gl";
import { useTranslation } from "react-i18next";
import { Glyph } from "../style/glyphs";
import { useStations } from "../scenario/StationsContext";
import { MAX_CREWS, type ServiceName } from "../scenario/stations";
import { useMapView } from "./MapViewContext";
import { useMap } from "./MapContext";

type MarkerSize = "dot" | "small" | "full" | "large";
const ORDER: MarkerSize[] = ["dot", "small", "full", "large"];
/** Starting values: a plain dot for the whole city, a small icon for a district, the full icon for streets and a
 * large one close up, where the coverage under it is plain and the icon is there to be found and clicked. */
export const markerSize = (zoom: number): MarkerSize => (zoom < 11.5 ? "dot" : zoom < 13 ? "small" : zoom < 15 ? "full" : "large");
/** At least the full icon: the Stations task and a chosen station. */
const atLeastFull = (s: MarkerSize): MarkerSize => (ORDER.indexOf(s) < 2 ? "full" : s);

/** One HTML marker per station; its button is drawn with React through a portal. */
export function StationLayer() {
  const map = useMap();
  const { service, view, task } = useMapView();
  const { t } = useTranslation();
  const s = useStations();
  const markers = useRef(new Map<string, { m: maplibregl.Marker; el: HTMLDivElement }>());
  const [, rerender] = useState(0);
  // markers shrink as the map zooms out, so the coverage under them stays readable
  const [size, setSize] = useState<MarkerSize>("full");
  useEffect(() => {
    if (!map) return;
    const update = () => setSize(markerSize(map.getZoom()));
    update();
    map.on("zoom", update);
    return () => { map.off("zoom", update); };
  }, [map]);

  useEffect(() => {
    if (!map) return;
    const have = markers.current;
    const want = new Set(s.stations.map((x) => x.id));
    for (const [id, { m }] of have) if (!want.has(id)) { m.remove(); have.delete(id); }
    for (const st of s.stations) {
      const got = have.get(st.id);
      if (got) got.m.setLngLat(st.location);
      else {
        const el = document.createElement("div");
        const m = new maplibregl.Marker({ element: el }).setLngLat(st.location).addTo(map);
        have.set(st.id, { m, el });
      }
    }
    rerender((n) => n + 1);
  }, [map, s.stations]);
  useEffect(() => () => { for (const { m } of markers.current.values()) m.remove(); markers.current.clear(); }, [map]);

  // placing: a map click puts the station there; with a station open, it only closes it
  useLayoutEffect(() => {
    if (!map) return;
    const placing = s.mode?.kind === "add" || s.mode?.kind === "move";
    if (!placing) return;                    // the cursor is left to whichever tool is placing
    map.getCanvas().style.cursor = "crosshair";
    const click = (e: maplibregl.MapMouseEvent) => {
      if (s.mode?.kind === "add" && s.selected) { s.select(null); return; }
      s.place([e.lngLat.lng, e.lngLat.lat]);
    };
    map.on("click", click);
    return () => { map.off("click", click); map.getCanvas().style.cursor = ""; };
  }, [map, s.mode, s.place, s]);

  return (
    <>
      {s.stations.map((st) => {
        const el = markers.current.get(st.id)?.el;
        if (!el) return null;
        const name = st.name ?? t("stations.new_name", { id: st.id.replace("new", "") });
        const cls = ["station-marker", st.added ? "added" : "", st.moved || st.crewsChanged ? "changed" : "",
          s.selected?.id === st.id ? "selected" : ""].join(" ");
        return createPortal(
          <button type="button" className={cls} data-muted={task === "explore" && (view === "areas" || view === "streets") && st.service !== service}
            data-station={st.id} data-service={st.service} data-size={s.selected?.id === st.id || task === "stations" ? atLeastFull(size) : size}
            title={t("stations.marker", { name, service: t(`service.${st.service}`), crews: st.crews })}
            aria-label={t("stations.marker", { name, service: t(`service.${st.service}`), crews: st.crews })}
            aria-pressed={s.selected?.id === st.id}
            onClick={(e) => { e.stopPropagation(); if (s.mode?.kind === "move") return;
              s.select(s.selected?.id === st.id ? null : st.id); }}>
            <Glyph name={st.service} size={14} />
          </button>, el, st.id);
      })}
    </>
  );
}

export function Stepper({ label, value, min, max, onChange }: { label: string; value: number; min: number; max: number; onChange: (n: number) => void }) {
  const { t } = useTranslation();
  return (
    <div className="stepper" role="group" aria-label={label}>
      <span className="muted">{label}</span>
      <button type="button" className="btn" id={label === t("stations.crews") && value >= max ? "edit-station-crews" : undefined} aria-label={t("stations.less", { what: label })} disabled={value <= min}
        onClick={() => onChange(value - 1)}><Glyph name="minus" size={12} /></button>
      <output className="num" aria-label={label}>{value}</output>
      <button type="button" className="btn" id={label === t("stations.crews") && value < max ? "edit-station-crews" : undefined} aria-label={t("stations.more", { what: label })} disabled={value >= max}
        onClick={() => onChange(value + 1)}><Glyph name="plus" size={12} /></button>
    </div>
  );
}

/** What the next added station will be: its service and crews, always on show in the Stations task. */
export function StationDraft() {
  const { t } = useTranslation();
  const s = useStations();
  const d = s.draft;
  return (
    <>
      {(["ambulance", "fire"] as ServiceName[]).map((svc) => (
        <button key={svc} type="button" className={d.service === svc ? "btn on" : "btn"} aria-pressed={d.service === svc}
          disabled={!s.base} onClick={() => s.setDraft({ ...d, service: svc })}>
          <Glyph name={svc} /> <span className="btn-label">{t(`stations.add_${svc}`)}</span>
        </button>
      ))}
      <div className="btn station-crews">
        <Stepper label={t("stations.crews")} value={d.crews} min={1} max={MAX_CREWS} onChange={(n) => s.setDraft({ ...d, crews: n })} />
      </div>
    </>
  );
}

/** The selected station: crews, busy crews, move and remove. */
export function StationEditor() {
  const { t } = useTranslation();
  const s = useStations();
  const st = s.selected;
  if (!st) return null;
  const name = st.name ?? t("stations.new_name", { id: st.id.replace("new", "") });
  const moving = s.mode?.kind === "move";
  return (
    <div className="station-editor box" role="dialog" aria-label={name} data-testid="station-editor">
      <strong><Glyph name={st.service} size={12} /> {name}</strong>
      <Stepper label={t("stations.crews")} value={st.crews} min={0} max={MAX_CREWS}
        onChange={(n) => s.setCrews(st.id, n, Math.min(st.busy, n))} />
      <Stepper label={t("stations.busy")} value={st.busy} min={0} max={st.crews} onChange={(n) => s.setCrews(st.id, st.crews, n)} />
      <button type="button" className={moving ? "btn on" : "btn"} aria-pressed={moving}
        onClick={() => s.setMode(moving ? null : { kind: "move", id: st.id })}>{t("stations.move")}</button>
      <button type="button" className="btn" onClick={() => s.remove(st.id)}>{t("stations.remove")}</button>
      <button type="button" className="btn btn-plain" aria-label={t("stations.close")} onClick={() => { s.cancel(); s.select(null); }}>
        <Glyph name="close" size={12} /></button>
    </div>
  );
}
