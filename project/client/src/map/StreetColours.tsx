import { useLimits } from "../screens/model";
// coverage/view rule 1: every street coloured by its time (core/view/time-scale),
// set as feature state on the street tiles, keyed by street id (core/stack rule 5).
import { useEffect } from "react";
import type { Map as MapLibreMap } from "maplibre-gl";
import { useRun } from "../run/RunContext";
import type { StreetTimes } from "../run/runs";
import { useScenario } from "../scenario/ScenarioContext";
import { useMap, whenReady } from "./MapContext";
import { useMapView } from "./MapViewContext";
import { colourFor } from "./timeScale";
import { useCompare } from "../compare/CompareContext";
import { diffColours } from "../compare/compare";

/** Reading (P6-01): while a new result computes, the old colours fade to this opacity (usability rule 2). */
export const COMPUTING_OPACITY = 0.35;

export function streetColours(times: StreetTimes, limit: number, max: number): [number, string][] {
  const byTime = new Map<number | null, string>();
  return Object.entries(times).map(([id, t]) => {
    if (!byTime.has(t)) byTime.set(t, colourFor(t, limit, max));
    return [Number(id), byTime.get(t)!];
  });
}

export function paintStreets(map: MapLibreMap, colours: [number, string][]) {
  const target = { source: "streets", sourceLayer: "streets" };
  map.removeFeatureState(target);
  for (const [id, colour] of colours) map.setFeatureState({ ...target, id }, { colour });
}

export function StreetColours() {
  const map = useMap();
  const { result, computing } = useRun();
  const { view, service, long } = useMapView();
  const { scenario } = useScenario();
  const { limit, max, metric } = useLimits(scenario.parameters, service, long);
  const cmp = useCompare();
  const diff = cmp.active && cmp.result ? cmp.result.street_diff_s[service] : null;

  // Idle callbacks can fire out of order on slow tiles. Only the current scenario may paint.
  useEffect(() => {
    if (!map) return;
    let stale = false;
    whenReady(map, () => {
      if (stale || !map.getSource("streets")) return;
      if (!diff && !result) {                      // no result (a new scenario): neutral streets, nothing left over
        map.removeFeatureState({ source: "streets", sourceLayer: "streets" });
        delete (window as unknown as { __sctPainted?: string }).__sctPainted;
        return;
      }
      const chance = service === "ambulance" && result?.street_chance?.[metric];
      const colours = diff ? diffColours(diff) : chance ? Object.entries(chance).map(([id, p]): [number, string] =>
        [+id, colourFor((1 - p) * 10000, 5000, 10001)]) : streetColours(result!.street_time_s[service], limit, max);
      paintStreets(map, colours);
      const key = diff ? `compare|${cmp.result?.data_version_b}|${service}|${colours.length}`
        : `${result!.data_version}|${service}|${limit}|${max}|${colours.length}`;
      (window as unknown as { __sctPainted?: string }).__sctPainted = key;
    });
    return () => { stale = true; };
  }, [map, result, service, limit, max, metric, diff, cmp.result]);

  useEffect(() => {
    if (!map) return;
    let stale = false;
    const set = () => !stale && map.getLayer("streets") && map.setPaintProperty("streets", "line-opacity", view === "areas" || view === "population" ? 0.24 : computing && result ? COMPUTING_OPACITY : 1);
    whenReady(map, set);
    return () => { stale = true; };
  }, [map, computing, result, view]);

  return null;
}
