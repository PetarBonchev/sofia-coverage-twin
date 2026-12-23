// Future districts on the map: the square following the pointer while placing, the placed presets
// with their roads, access roads and gates, the picker and the editor (future-district/data).
import { createPortal } from "react-dom";
import { useMapView } from "./MapViewContext";
import { useMarkers } from "./markers";
import { useEffect, useRef } from "react";
import type { GeoJSONSource, Map as MapLibreMap, MapMouseEvent } from "maplibre-gl";
import { useTranslation } from "react-i18next";
import { Glyph } from "../style/glyphs";
import { useScenario } from "../scenario/ScenarioContext";
import { useDistrict } from "../scenario/DistrictContext";
import { PRESET_SIZE_M, inSquare, presetSquare, square, type PresetAddition, type PresetType } from "../scenario/additions";
import { largeNumber } from "../ui/format";
import { useMap, whenReady } from "./MapContext";

import { map as palette } from "../style/tokens";

export const DISTRICT_COLOURS = palette.district;
const STEP_DEG = 15;
type Feature = { type: "Feature"; properties: Record<string, unknown>; geometry: { type: string; coordinates: unknown } };
type FC = { type: "FeatureCollection"; features: Feature[] };
const fc = (features: Feature[]): FC => ({ type: "FeatureCollection", features });

function setData(map: MapLibreMap, id: string, data: FC) {
  (map.getSource(id) as GeoJSONSource | undefined)?.setData(data as never);
}

export function DistrictLayer() {
  const map = useMap();
  const { task } = useMapView();
  const { scenario } = useScenario();
  const d = useDistrict();
  const { t } = useTranslation();
  const pending = [...d.waiting.map((i) => ({ key: `a${i}`, at: (scenario.additions[i] as PresetAddition).location })),
    ...d.queue.map((q) => ({ key: `q${q.id}`, at: q.at }))];
  const markers = useMarkers(map, pending, "district-loading");
  const ghostAt = useRef<[number, number] | null>(null);

  // layers once
  useEffect(() => {
    if (!map) return;
    whenReady(map, () => {
      if (map.getSource("district-squares")) return;
      for (const id of ["district-squares", "district-roads", "district-buildings", "district-gates", "district-ghost"])
        map.addSource(id, { type: "geojson", data: fc([]) });
      map.addLayer({ id: "district-squares", type: "fill", source: "district-squares",
        paint: { "fill-color": DISTRICT_COLOURS.outline, "fill-opacity": ["case", ["get", "selected"], 0.14, 0.07] as never } });
      map.addLayer({ id: "district-squares-line", type: "line", source: "district-squares",
        paint: { "line-color": DISTRICT_COLOURS.outline, "line-width": 1.5, "line-dasharray": [2, 1.5] } });
      for (const link of [false, true]) {
        map.addLayer({ id: link ? "district-links" : "district-roads", type: "line", source: "district-roads",
          filter: ["==", ["get", "link"], link], layout: { "line-cap": "round" },
          paint: { "line-color": link ? DISTRICT_COLOURS.link : DISTRICT_COLOURS.road,
            "line-width": ["interpolate", ["linear"], ["zoom"], 11, 0.4, 13, 1, 16, 4],
            ...(link ? { "line-dasharray": [1.5, 1] } : {}) } });
      }
      map.addLayer({ id: "district-buildings", type: "fill", source: "district-buildings", maxzoom: 15,
        paint: { "fill-color": DISTRICT_COLOURS.block, "fill-outline-color": DISTRICT_COLOURS.edge } });
      map.addLayer({ id: "district-blocks", type: "fill-extrusion", source: "district-buildings", minzoom: 15,
        paint: { "fill-extrusion-height": ["get", "height"], "fill-extrusion-color": DISTRICT_COLOURS.block } });
      map.addLayer({ id: "district-edges", type: "line", source: "district-buildings",
        paint: { "line-color": DISTRICT_COLOURS.edge, "line-width": ["interpolate", ["linear"], ["zoom"], 13, 0.2, 16, 1.5] } });
      map.addLayer({ id: "district-gates", type: "circle", source: "district-gates",
        paint: { "circle-radius": 5, "circle-color": "#FFFFFF", "circle-stroke-width": 2.5,
          "circle-stroke-color": ["case", ["get", "connected"], DISTRICT_COLOURS.gateOk, DISTRICT_COLOURS.gateOff] as never } });
      map.addLayer({ id: "district-ghost", type: "line", source: "district-ghost",
        paint: { "line-color": DISTRICT_COLOURS.outline, "line-width": 2 } });
    });
  }, [map]);

  // the placed presets' squares, and what the server made of them
  useEffect(() => {
    if (!map) return;
    let stale = false;
    const draw = () => {
      if (stale) return;
      const squares = scenario.additions.map((a, i) => a.kind === "preset" ? {
        type: "Feature" as const, properties: { index: i, selected: d.selected === i },
        geometry: { type: "Polygon" as const, coordinates: [presetSquare(a.type, a.location, a.rotation)] } } : null)
        .filter((f): f is NonNullable<typeof f> => f !== null);
      const queued = d.queue.map((q) => ({ type: "Feature" as const, properties: { selected: false },
        geometry: { type: "Polygon" as const, coordinates: [presetSquare(q.type, q.at, q.rotation)] } }));
      setData(map, "district-squares", fc([...squares, ...queued]));
      const ad = d.added;
      setData(map, "district-roads", fc((ad?.roads ?? []).filter((r) => !r.link || r.addition === d.selected).map((r) => ({ type: "Feature", properties: { link: r.link, addition: r.addition },
        geometry: { type: "LineString", coordinates: r.line } }))));
      // Presets store centres and areas. Rotate equivalent-area squares with the layout.
      setData(map, "district-buildings", fc((ad?.buildings ?? []).map(b => {
        const a = scenario.additions[b.addition];
        const ring = square(b.location, Math.sqrt(b.footprint_m2 || 100), a?.kind === "preset" ? a.rotation : 0);
        return { type: "Feature", properties: { height: (b.levels || 1.5) * 3 },
          geometry: { type: "Polygon", coordinates: [ring] } };
      })));
      setData(map, "district-gates", fc((ad?.gates ?? []).filter((g) => g.addition === d.selected).map((g) => ({ type: "Feature", properties: { connected: g.connected },
        geometry: { type: "Point", coordinates: [g.lon, g.lat] } }))));
      (window as unknown as { __sctDistrict?: string }).__sctDistrict =
        `${squares.length}|${ad?.roads.filter((r) => r.link).length ?? "-"}|${ad?.gates.filter((g) => !g.connected).length ?? "-"}`;
    };
    // a click shows at once, also while the map's own tiles are loading
    if (map.getSource("district-ghost")) draw(); else map.once("idle", draw);
    return () => { stale = true; };
  }, [map, scenario.additions, d.added, d.selected, d.queue]);

  // placing or moving: the square follows the pointer; a click puts it there
  useEffect(() => {
    if (!map) return;
    const placing = d.mode?.kind === "place" || d.mode?.kind === "move";
    const mode = d.mode;
    const typeRot = (): [PresetType, number] | null => {
      if (mode?.kind === "place") return [mode.type, mode.rotation];
      if (mode?.kind === "move") { const a = scenario.additions[mode.index] as PresetAddition; return a ? [a.type, a.rotation] : null; }
      return null;
    };
    const ghost = (at: [number, number] | null) => {
      if (!map.getSource("district-ghost")) { map.once("idle", () => ghost(at)); return; }
      const tr = typeRot();
      (window as unknown as { __sctGhost?: number }).__sctGhost = at && tr ? 1 : 0;
      setData(map, "district-ghost", fc(at && tr ? [{ type: "Feature", properties: {},
        geometry: { type: "LineString", coordinates: presetSquare(tr[0], at, tr[1]) } }] : []));
    };
    if (!placing) { ghost(null); return; }
    map.getCanvas().style.cursor = "crosshair";
    ghost(ghostAt.current ?? [map.getCenter().lng, map.getCenter().lat]);
    const moveH = (e: MapMouseEvent) => { ghostAt.current = [e.lngLat.lng, e.lngLat.lat]; ghost(ghostAt.current); };
    const click = (e: MapMouseEvent) => {
      const at: [number, number] = [e.lngLat.lng, e.lngLat.lat];
      // a click on a placed one opens it; anywhere else it places the next
      const on = mode?.kind === "place" ? scenario.additions.findLastIndex((a) => a.kind === "preset" && inSquare(at, { ...a, at: a.location })) : -1;
      if (on >= 0) d.select(on); else d.place(at);
    };
    map.on("mousemove", moveH);
    map.on("click", click);
    return () => { map.off("mousemove", moveH); map.off("click", click); map.getCanvas().style.cursor = ""; ghost(null); };
  }, [map, d.mode, d.place, scenario.additions, d]);

  // a click on a placed square chooses it
  useEffect(() => {
    if (!map) return;
    const click = (e: MapMouseEvent) => {
      if (d.mode || task !== "district") return;
      const f = map.queryRenderedFeatures(e.point, { layers: ["district-squares"] })[0];
      if (f) d.select(Number(f.properties.index));
    };
    map.on("click", click);
    return () => { map.off("click", click); };
  }, [map, d, task]);
  return <>{pending.map(({key}) => {
    const el = markers.get(key)?.el;
    return el ? createPortal(d.failed ? <span role="status">{t("error.server")}</span>
      : <span role="status" className="spinner" aria-label={t("guide.drawing")} />, el, key) : null;
  })}</>;
}

function Figures({ type }: { type: PresetType }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language === "bg" ? "bg" : "en";
  const p = useDistrict().presets?.find((x) => x.type === type);
  if (!p) return null;
  return (
    <span className="muted preset-figures">
      {t("district.figures", { residents: largeNumber(p.residents, lang), buildings: largeNumber(p.buildings, lang),
        size: largeNumber(PRESET_SIZE_M[type], lang) })}
    </span>
  );
}

function Rotation({ value, onChange }: { value: number; onChange: (deg: number) => void }) {
  const { t } = useTranslation();
  return (
    <div className="stepper" role="group" aria-label={t("district.rotation")}>
      <span className="muted">{t("district.rotation")}</span>
      <button type="button" className="btn" aria-label={t("district.rotate_left")} onClick={() => onChange(value - STEP_DEG)}>↺</button>
      <output className="num" aria-label={t("district.rotation")}>{value}°</output>
      <button type="button" className="btn" aria-label={t("district.rotate_right")} onClick={() => onChange(value + STEP_DEG)}>↻</button>
    </div>
  );
}

/** The preset picker, the placing box, or the box of the chosen placed preset. */
export function DistrictEditor() {
  const { t } = useTranslation();
  const { scenario } = useScenario();
  const d = useDistrict();
  if (d.mode?.kind === "choose") {
    return (
      <div className="district-picker box" role="dialog" aria-label={t("district.choose")} data-testid="district-picker">
        <ul role="listbox" aria-label={t("district.choose")}>
          {(d.presets ?? []).map((p) => (
            <li key={p.type}>
              <button type="button" role="option" aria-selected={d.last?.type === p.type} className={d.last?.type === p.type ? "on" : ""}
                onClick={() => d.choose({ type: p.type, rotation: d.last?.type === p.type ? d.last.rotation : 0 })}>
                <strong>{t(`district.types.${p.type}`)}</strong> <Figures type={p.type} />
              </button>
            </li>
          ))}
        </ul>
        <button type="button" className="btn" onClick={() => d.last ? d.choose(d.last) : d.cancel()}>{t("ui.cancel")}</button>
      </div>
    );
  }
  const i = d.selected;
  if (i === null && d.mode?.kind === "place") {
    const m = d.mode;
    const latest = scenario.additions.findLastIndex((a) => a.kind === "preset");
    const latestGates = (d.added?.gates ?? []).filter((g) => g.addition === latest);
    const latestOff = latestGates.filter((g) => !g.connected).length;
    return (
      <div className="station-editor box" role="dialog" aria-label={t(`district.types.${m.type}`)} data-testid="district-editor">
        <strong><Glyph name="district" size={12} /> {t(`district.types.${m.type}`)}</strong>
        <Rotation value={m.rotation} onChange={(deg) => d.choose({ type: m.type, rotation: ((deg % 360) + 360) % 360 })} />
        <button type="button" className="btn" onClick={() => d.setMode({ kind: "choose" })}>{t("district.change")}</button>
        {latest >= 0 && latestOff > 0 && <button type="button" className="link district-last" data-testid="district-last" onClick={() => d.select(latest)}>
          {t("district.last_gates", { n: latestOff, total: latestGates.length })}</button>}
        {d.refused && <span className="status-warning" role="alert" data-testid="district-refused">
          {t("district.no_room", { share: Math.round(d.refused.built_share * 100), limit: Math.round(d.refused.limit * 100) })}</span>}
      </div>
    );
  }
  if (i === null) return null;
  const a = scenario.additions[i];
  if (!a || a.kind !== "preset") return null;
  const moving = d.mode?.kind === "move";
  const notices = (d.added?.notices ?? []).filter((n) => n.params.addition === i);
  return (
    <div className="station-editor box" role="dialog" aria-label={t(`district.types.${a.type}`)} data-testid="district-editor">
      <div className="district-head">
        <strong><Glyph name="district" size={12} /> {t(`district.types.${a.type}`)}</strong>
        <Figures type={a.type} />
        <button type="button" className="btn btn-plain" aria-label={t("district.close")} onClick={() => { d.cancel(); d.select(null); }}>
          <Glyph name="close" size={12} /></button>
      </div>
      <Rotation value={a.rotation} onChange={(deg) => d.rotate(i, deg)} />
      <button type="button" className={moving ? "btn on" : "btn"} aria-pressed={moving}
        onClick={() => d.setMode(moving ? null : { kind: "move", index: i })}>{t("stations.move")}</button>
      <button type="button" className="btn" onClick={() => d.remove(i)}>{t("stations.remove")}</button>
      {notices.length > 0 && (
        <details className="district-notices" data-testid="district-notices">
          <summary>{t("guide.gates", { n: notices.filter(n => n.code === "gate_unconnected").length,
            total: d.added?.gates.filter(g => g.addition === i).length })}</summary>
          {t("guide.radius", { radius: scenario.parameters.gate_radius ?? 200 })}
          <ul>{notices.map((n, k) => <li key={k}>{t(`district.${n.code}`, { gate: (n.params.gate ?? 0) + 1 })}</li>)}</ul>
        </details>
      )}
    </div>
  );
}

/** The legend of the open district's gates and access roads (usability rule 14). */
export function DistrictLegend() {
  const { t } = useTranslation();
  const { added, selected } = useDistrict();
  const gates = selected === null ? [] : (added?.gates ?? []).filter((g) => g.addition === selected);
  if (!gates.length) return null;
  const ok = gates.some((g) => g.connected), off = gates.some((g) => !g.connected);
  return (
    <div className="legend-row" data-testid="district-legend">
      {ok && <span><i className="line" style={{ borderColor: DISTRICT_COLOURS.link }} /> {t("district.legend.link")}</span>}
      {ok && <span><i className="ring" style={{ borderColor: DISTRICT_COLOURS.gateOk }} /> {t("district.legend.gate_ok")}</span>}
      {off && <span><i className="ring" style={{ borderColor: DISTRICT_COLOURS.gateOff }} /> {t("district.legend.gate_off")}</span>}
    </div>
  );
}
