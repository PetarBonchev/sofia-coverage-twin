// coverage/view rule 1: every street coloured by its time (core/view/time-scale),
// set as feature state on the street tiles, keyed by street id (core/stack rule 5).
import { useEffect, useRef } from "react";
import type { Map as MapLibreMap } from "maplibre-gl";
import { useRun } from "../run/RunContext";
import type { StreetTimes } from "../run/runs";
import { useScenario } from "../scenario/ScenarioContext";
import { useMap, whenReady } from "./MapContext";
import { useMapView } from "./MapViewContext";
import { colourFor, limitsOf } from "./timeScale";
import { useCompare } from "../compare/CompareContext";
import { diffColours } from "../compare/compare";

/** Reading (P6-01): while a new result computes, the old colours fade to this opacity (usability rule 2). */
export const COMPUTING_OPACITY = 0.35;

export function streetColours(times: StreetTimes, limit: number, max: number): [number, string][] {
  return Object.entries(times).map(([id, t]) => [Number(id), colourFor(t, limit, max)]);
}

export function paintStreets(map: MapLibreMap, colours: [number, string][]) {
  const target = { source: "streets", sourceLayer: "streets" };
  map.removeFeatureState(target);
  for (const [id, colour] of colours) map.setFeatureState({ ...target, id }, { colour });
}

export function StreetColours() {
  const map = useMap();
  const { result, computing } = useRun();
  const { service } = useMapView();
  const { scenario } = useScenario();
  const { limit, max } = limitsOf(scenario.parameters, service);
  const painted = useRef<string>("");
  const cmp = useCompare();
  const diff = cmp.active && cmp.result ? cmp.result.street_diff_s[service] : null;

  // compare/logic: while compare is on, every street shows A − B on the difference scale (core/view/style rule 8)
  useEffect(() => {
    if (!map || !diff) return;
    const key = `compare|${cmp.result?.data_version_b}|${service}|${Object.keys(diff).length}`;
    whenReady(map, () => {
      if (!map.getSource("streets")) return;
      paintStreets(map, diffColours(diff));
      painted.current = key;
      (window as unknown as { __sctPainted?: string }).__sctPainted = key;
    });
  }, [map, diff, service, cmp.result]);

  useEffect(() => {
    if (!map || !result || diff) return;
    const key = `${result.data_version}|${service}|${limit}|${max}|${Object.keys(result.street_time_s[service]).length}`;
    const apply = () => {
      if (!map.getSource("streets")) return;
      paintStreets(map, streetColours(result.street_time_s[service], limit, max));
      painted.current = key;
      (window as unknown as { __sctPainted?: string }).__sctPainted = key;
    };
    whenReady(map, apply);
  }, [map, result, service, limit, max, diff]);

  useEffect(() => {
    if (!map) return;
    const set = () => map.getLayer("streets") && map.setPaintProperty("streets", "line-opacity", computing && result ? COMPUTING_OPACITY : 1);
    whenReady(map, set);
  }, [map, computing, result]);

  return null;
}
