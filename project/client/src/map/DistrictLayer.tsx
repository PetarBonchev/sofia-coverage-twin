// Future districts on the map: the square following the pointer while placing, the placed presets
// with their roads, access roads and gates, the picker and the editor (future-district/data).
import { useEffect, useRef } from "react";
import type { GeoJSONSource, Map as MapLibreMap, MapMouseEvent } from "maplibre-gl";
import { useTranslation } from "react-i18next";
import { Glyph } from "../style/glyphs";
import { useScenario } from "../scenario/ScenarioContext";
import { useDistrict } from "../scenario/DistrictContext";
import { PRESET_SIZE_M, presetSquare, type PresetAddition, type PresetType } from "../scenario/additions";
import { largeNumber } from "../ui/format";
import { useMap, whenReady } from "./MapContext";

export const DISTRICT_COLOURS = { road: "#3B3833", link: "#4A55A2", gateOk: "#2E7D4F", gateOff: "#B3261E", outline: "#4A55A2" };
const STEP_DEG = 15;
type Feature = { type: "Feature"; properties: Record<string, unknown>; geometry: { type: string; coordinates: unknown } };
type FC = { type: "FeatureCollection"; features: Feature[] };
const fc = (features: Feature[]): FC => ({ type: "FeatureCollection", features });

function setData(map: MapLibreMap, id: string, data: FC) {
  (map.getSource(id) as GeoJSONSource | undefined)?.setData(data as never);
}

export function DistrictLayer() {
  const map = useMap();
  const { scenario } = useScenario();
  const d = useDistrict();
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
      map.addLayer({ id: "district-roads", type: "line", source: "district-roads", layout: { "line-cap": "round" },
        paint: { "line-color": ["case", ["get", "link"], DISTRICT_COLOURS.link, DISTRICT_COLOURS.road] as never,
          "line-width": ["interpolate", ["linear"], ["zoom"], 12, 1.5, 16, 4] as never,
          "line-dasharray": ["case", ["get", "link"], ["literal", [1.5, 1]], ["literal", [1, 0]]] as never } });
      map.addLayer({ id: "district-buildings", type: "circle", source: "district-buildings",
        paint: { "circle-radius": ["interpolate", ["linear"], ["zoom"], 12, 1.5, 16, 4] as never, "circle-color": DISTRICT_COLOURS.road } });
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
    whenReady(map, () => {
      const squares = scenario.additions.map((a, i) => a.kind === "preset" ? {
        type: "Feature" as const, properties: { index: i, selected: d.selected === i },
        geometry: { type: "Polygon" as const, coordinates: [presetSquare(a.type, a.location, a.rotation)] } } : null)
        .filter((f): f is NonNullable<typeof f> => f !== null);
      setData(map, "district-squares", fc(squares));
      const ad = d.added;
      setData(map, "district-roads", fc((ad?.roads ?? []).map((r) => ({ type: "Feature", properties: { link: r.link, addition: r.addition },
        geometry: { type: "LineString", coordinates: r.line } }))));
      setData(map, "district-buildings", fc((ad?.buildings ?? []).map((b) => ({ type: "Feature", properties: {},
        geometry: { type: "Point", coordinates: b.location } }))));
      setData(map, "district-gates", fc((ad?.gates ?? []).map((g) => ({ type: "Feature", properties: { connected: g.connected },
        geometry: { type: "Point", coordinates: [g.lon, g.lat] } }))));
      (window as unknown as { __sctDistrict?: string }).__sctDistrict =
        `${squares.length}|${ad?.roads.filter((r) => r.link).length ?? "-"}|${ad?.gates.filter((g) => !g.connected).length ?? "-"}`;
    });
  }, [map, scenario.additions, d.added, d.selected]);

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
    const ghost = (at: [number, number] | null) => whenReady(map, () => {
      const tr = typeRot();
      (window as unknown as { __sctGhost?: number }).__sctGhost = at && tr ? 1 : 0;
      setData(map, "district-ghost", fc(at && tr ? [{ type: "Feature", properties: {},
        geometry: { type: "LineString", coordinates: presetSquare(tr[0], at, tr[1]) } }] : []));
    });
    if (!placing) { ghost(null); return; }
    map.getCanvas().style.cursor = "crosshair";
    ghost(ghostAt.current ?? [map.getCenter().lng, map.getCenter().lat]);
    const moveH = (e: MapMouseEvent) => { ghostAt.current = [e.lngLat.lng, e.lngLat.lat]; ghost(ghostAt.current); };
    const click = (e: MapMouseEvent) => d.place([e.lngLat.lng, e.lngLat.lat]);
    map.on("mousemove", moveH);
    map.on("click", click);
    return () => { map.off("mousemove", moveH); map.off("click", click); map.getCanvas().style.cursor = ""; ghost(null); };
  }, [map, d.mode, d.place, scenario.additions, d]);

  // a click on a placed square chooses it
  useEffect(() => {
    if (!map) return;
    const click = (e: MapMouseEvent) => {
      if (d.mode) return;
      const f = map.queryRenderedFeatures(e.point, { layers: ["district-squares"] })[0];
      if (f) d.select(Number(f.properties.index));
    };
    map.on("click", click);
    return () => { map.off("click", click); };
  }, [map, d]);
  return null;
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
      {p.approximate && <> · <span className="status-warning">{t("district.approximate")}</span></>}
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
              <button type="button" role="option" aria-selected={false} onClick={() => d.setMode({ kind: "place", type: p.type, rotation: 0 })}>
                <strong>{t(`district.types.${p.type}`)}</strong> <Figures type={p.type} />
              </button>
            </li>
          ))}
        </ul>
        <button type="button" className="btn" onClick={d.cancel}>{t("ui.cancel")}</button>
      </div>
    );
  }
  if (d.mode?.kind === "place") {
    const m = d.mode;
    return (
      <div className="station-editor box" role="dialog" aria-label={t(`district.types.${m.type}`)} data-testid="district-editor">
        <strong><Glyph name="district" size={12} /> {t(`district.types.${m.type}`)}</strong>
        <Rotation value={m.rotation} onChange={(deg) => d.setMode({ ...m, rotation: ((deg % 360) + 360) % 360 })} />
        <button type="button" className="btn" onClick={d.cancel}>{t("ui.cancel")}</button>
      </div>
    );
  }
  const i = d.selected;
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
        <p className="error-line district-notices" data-testid="district-notices">
          {notices.map((n) => t(`district.${n.code}`, { gate: (n.params.gate ?? 0) + 1 })).join(" ")}
        </p>
      )}
    </div>
  );
}

/** The legend of the district colours (usability rule 14), shown while there are additions. */
export function DistrictLegend() {
  const { t } = useTranslation();
  const { scenario } = useScenario();
  if (!scenario.additions.length) return null;
  return (
    <div className="district-legend box" data-testid="district-legend">
      <span><i className="line" style={{ borderColor: DISTRICT_COLOURS.link }} /> {t("district.legend.link")}</span>
      <span><i className="dot" style={{ borderColor: DISTRICT_COLOURS.gateOk }} /> {t("district.legend.gate_ok")}</span>
      <span><i className="dot" style={{ borderColor: DISTRICT_COLOURS.gateOff }} /> {t("district.legend.gate_off")}</span>
    </div>
  );
}
