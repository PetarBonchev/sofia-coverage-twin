import { useModel } from "../screens/model";
// population/view: a heat map of people present or residents (rules 1-7).
import { createContext, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type { ImageSource } from "maplibre-gl";
import { useTranslation } from "react-i18next";
import { runJob, runsApi } from "../run/runs";
import { useScenario } from "../scenario/ScenarioContext";
import { useMap, whenReady } from "./MapContext";
import { useMapView } from "./MapViewContext";
import { legendRows, populationPixels } from "./population";

export type PopMode = "present" | "residents";
export type PopulationGrid = { width: number; height: number; corners: [number, number][]; empty: number;
  edges: Record<PopMode, number[]>; people: Record<PopMode, string>; hour: number; data_version: string };

type Ctx = { mode: PopMode; setMode: (m: PopMode) => void; grid: PopulationGrid | null; loading: boolean };
const PopCtx = createContext<Ctx | null>(null);
export const usePopulation = () => {
  const c = useContext(PopCtx);
  if (!c) throw new Error("usePopulation outside PopulationProvider");
  return c;
};

function decode(b64: string): Uint16Array {
  const bin = atob(b64);
  const out = new Uint16Array(bin.length / 2);
  for (let i = 0; i < out.length; i++) out[i] = bin.charCodeAt(2 * i) | (bin.charCodeAt(2 * i + 1) << 8);
  return out;
}

export function PopulationProvider({ children, api = runsApi, pollMs = 400 }: { children: ReactNode; api?: typeof runsApi; pollMs?: number }) {
  const { view } = useMapView();
  const { scenario } = useScenario();
  const [mode, setMode] = useState<PopMode>("present");
  const [grid, setGrid] = useState<PopulationGrid | null>(null);
  const [loading, setLoading] = useState(false);
  const asked = useRef("");
  const seq = useRef(0);
  // rule 1: only the scenario's time matters
  const key = JSON.stringify([scenario.time, scenario.holiday, useModel()?.revision]);
  useEffect(() => {
    if (view !== "population" || asked.current === key) return;
    asked.current = key;
    const mine = ++seq.current;
    setLoading(true);
    runJob<PopulationGrid>(api, "population", { scenario: { time: scenario.time, holiday: scenario.holiday } }, () => {},
      () => mine !== seq.current, pollMs)
      .then((g) => { if (g && mine === seq.current) setGrid(g); })
      .catch(() => { if (mine === seq.current) asked.current = ""; })
      .finally(() => { if (mine === seq.current) setLoading(false); });
  }, [view, key, scenario.time, scenario.holiday, api, pollMs]);
  const ctx = useMemo(() => ({ mode, setMode, grid, loading }), [mode, grid, loading]);
  return <PopCtx.Provider value={ctx}>{children}</PopCtx.Provider>;
}

export function PopulationLayer() {
  const map = useMap();
  const { view } = useMapView();
  const { mode, grid } = usePopulation();
  const on = view === "population";
  useEffect(() => {
    if (!map) return;
    let obsolete = false;
    whenReady(map, () => {
      if (obsolete) return;
      if (grid && on) {
        const canvas = document.createElement("canvas");
        canvas.width = grid.width;
        canvas.height = grid.height;
        const px = populationPixels(decode(grid.people[mode]), grid.edges[mode], grid.empty);
        canvas.getContext("2d")!.putImageData(new ImageData(px as unknown as Uint8ClampedArray<ArrayBuffer>, grid.width, grid.height), 0, 0);
        const url = canvas.toDataURL();
        const coordinates = grid.corners as [[number, number], [number, number], [number, number], [number, number]];
        const src = map.getSource("population") as ImageSource | undefined;
        if (src) src.updateImage({ url, coordinates });
        else {
          map.addSource("population", { type: "image", url, coordinates });
          // rule 4: a smooth surface (linear resampling between cells), under the streets
          map.addLayer({ id: "population", type: "raster", source: "population",
            paint: { "raster-opacity": 0.85, "raster-resampling": "linear", "raster-fade-duration": 0 } }, "street-edges");
        }
      }
      if (map.getLayer("population")) map.setLayoutProperty("population", "visibility", on ? "visible" : "none");
      (window as unknown as { __sctPopulation?: string }).__sctPopulation = `${mode}|${on}|${grid ? grid.hour : "-"}`;
    });
    return () => { obsolete = true; };
  }, [map, grid, mode, on]);
  return null;
}

/** Top-right box in the population view: the legend (rule 7), bands with their edges in people per 100 m point. */
export function PopulationBox() {
  const { t } = useTranslation();
  const { mode, grid } = usePopulation();
  const rows = grid ? legendRows(grid.edges[mode]) : [];
  const edges = rows.length ? [rows[0].from, ...rows.map((r) => r.to)] : [];
  return (
    <div className="population-box box" data-testid="population-box">
      <span className="muted pop-caption">{t("population.per_point")}</span>
      <div className="pop-scale">
        <ul className="pop-legend" aria-label={t("population.legend")}>
          {rows.map((r, i) => (
            <li key={i} title={t("population.range", { from: r.from, to: r.to })}
              aria-label={t("population.range", { from: r.from, to: r.to })} style={{ background: r.colour }} />
          ))}
        </ul>
        <div className="pop-edges mono" aria-hidden="true">{edges.map((e, i) => <span key={i}>{e}</span>)}</div>
      </div>
    </div>
  );
}
