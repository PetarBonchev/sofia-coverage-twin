// Stations on the map (core/view/map rule 3: visible in every view) and the station editor.
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import maplibregl from "maplibre-gl";
import { useTranslation } from "react-i18next";
import { Glyph } from "../style/glyphs";
import { useStations } from "../scenario/StationsContext";
import { MAX_CREWS, type ServiceName } from "../scenario/stations";
import { useMapView } from "./MapViewContext";
import { useMap } from "./MapContext";

/** One HTML marker per station; its button is drawn with React through a portal. */
export function StationLayer() {
  const map = useMap();
  const { service, view, task } = useMapView();
  const { t } = useTranslation();
  const s = useStations();
  const markers = useRef(new Map<string, { m: maplibregl.Marker; el: HTMLDivElement }>());
  const [, rerender] = useState(0);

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

  // placing: the next map click puts the station there
  useEffect(() => {
    if (!map) return;
    const placing = s.mode?.kind === "add" || s.mode?.kind === "move";
    map.getCanvas().style.cursor = placing ? "crosshair" : "";
    if (!placing) return;
    const click = (e: maplibregl.MapMouseEvent) => s.place([e.lngLat.lng, e.lngLat.lat]);
    map.on("click", click);
    return () => { map.off("click", click); };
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
            data-station={st.id} data-service={st.service}
            title={t("stations.marker", { name, service: t(`service.${st.service}`), crews: st.crews })}
            aria-label={t("stations.marker", { name, service: t(`service.${st.service}`), crews: st.crews })}
            aria-pressed={s.selected?.id === st.id}
            onClick={(e) => { e.stopPropagation(); if (s.mode?.kind === "add" || s.mode?.kind === "move") return;
              s.select(s.selected?.id === st.id && s.mode?.kind !== "pick" ? null : st.id); if (s.mode?.kind === "pick") s.setMode(null); }}>
            <Glyph name={st.service} size={14} />
          </button>, el, st.id);
      })}
    </>
  );
}

function Stepper({ label, value, min, max, onChange }: { label: string; value: number; min: number; max: number; onChange: (n: number) => void }) {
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

/** The box for a new station (service and crews, then a map click) or the selected station. */
export function StationEditor() {
  const { t } = useTranslation();
  const s = useStations();
  if (s.mode?.kind === "add") {
    const m = s.mode;
    return (
      <div className="station-editor box" role="dialog" aria-label={t("stations.new")} data-testid="station-editor">
        <strong>{t("stations.new")}</strong>
        <div className="segmented" role="radiogroup" aria-label={t("map.service")}>
          {(["ambulance", "fire"] as ServiceName[]).map((svc) => (
            <button key={svc} type="button" role="radio" aria-checked={m.service === svc} className={m.service === svc ? "on" : ""}
              onClick={() => s.setMode({ ...m, service: svc })}><Glyph name={svc} size={12} /> {t(`service.${svc}`)}</button>
          ))}
        </div>
        <Stepper label={t("stations.crews")} value={m.crews} min={1} max={MAX_CREWS} onChange={(n) => s.setMode({ ...m, crews: n })} />
        <button type="button" className="btn" onClick={s.cancel}>{t("ui.cancel")}</button>
      </div>
    );
  }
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
