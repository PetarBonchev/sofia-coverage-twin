// The areas view (coverage/view rule 2): an `areas` job gives the time of every map cell;
// they are painted on a canvas and laid on the map under the streets.
import { useEffect, useRef, useState } from "react";
import type { ExpressionSpecification, ImageSource } from "maplibre-gl";
import { useRun } from "../run/RunContext";
import { runJob, runsApi, type AreaGrid } from "../run/runs";
import { useScenario } from "../scenario/ScenarioContext";
import { useMap, whenReady } from "./MapContext";
import { useMapView } from "./MapViewContext";
import { areaPixels, decodeTimes } from "./areas";
import { MAP_COLOURS } from "./style";
import { limitsOf } from "./timeScale";

const STREET_COLOUR = ["coalesce", ["feature-state", "colour"], MAP_COLOURS.streetNoResult] as unknown as ExpressionSpecification;

export function AreaLayer({ api = runsApi, pollMs = 400 }: { api?: typeof runsApi; pollMs?: number }) {
  const map = useMap();
  const { view, service } = useMapView();
  const { result } = useRun();
  const { scenario } = useScenario();
  const [grid, setGrid] = useState<AreaGrid | null>(null);
  const asked = useRef<string>("");
  const seq = useRef(0);
  const { limit, max } = limitsOf(scenario.parameters, service);
  const on = view === "areas";

  // fetch the grid for the scenario of the current result, when the view is on
  useEffect(() => {
    if (!on || !result) return;
    // Changing the display limit does not change travel times.
    const parameters = { ...scenario.parameters };
    delete parameters.limit_s;
    const key = JSON.stringify({ ...scenario, parameters }) + result.data_version;
    if (asked.current === key) return;
    asked.current = key;
    setGrid(null);
    const mine = ++seq.current;
    runJob<AreaGrid>(api, "areas", { scenario }, () => {}, () => mine !== seq.current, pollMs)
      .then((g) => { if (g && mine === seq.current) setGrid(g); })
      .catch(() => { if (mine === seq.current) asked.current = ""; });
  }, [on, result, scenario, api, pollMs]);

  // paint it
  useEffect(() => {
    if (!map) return;
    let obsolete = false;
    const apply = () => {
      if (obsolete) return;
      // the coverage colours belong to the streets view; other views show neutral streets
      if (map.getLayer("streets")) map.setPaintProperty("streets", "line-color", view !== "streets" ? MAP_COLOURS.streetNoResult : STREET_COLOUR);
      if (!grid || !on) {
        (window as unknown as { __sctAreas?: string }).__sctAreas = grid ? `${service}|${limit}|false` : undefined;
        if (map.getLayer("areas")) map.setLayoutProperty("areas", "visibility", "none");
        return;
      }
      const canvas = document.createElement("canvas");
      canvas.width = grid.width;
      canvas.height = grid.height;
      const px = areaPixels(decodeTimes(grid.time_s[service]), limit, max, grid.outside, grid.not_reached);
      canvas.getContext("2d")!.putImageData(new ImageData(px as unknown as Uint8ClampedArray<ArrayBuffer>, grid.width, grid.height), 0, 0);
      const url = canvas.toDataURL();
      const coordinates = grid.corners as [[number, number], [number, number], [number, number], [number, number]];
      const src = map.getSource("areas") as ImageSource | undefined;
      if (src) src.updateImage({ url, coordinates });
      else {
        map.addSource("areas", { type: "image", url, coordinates });
        map.addLayer({ id: "areas", type: "raster", source: "areas",
          paint: { "raster-opacity": 0.85, "raster-resampling": "nearest", "raster-fade-duration": 0 } }, "street-edges");
      }
      map.setLayoutProperty("areas", "visibility", on ? "visible" : "none");
      (window as unknown as { __sctAreas?: string }).__sctAreas = `${service}|${limit}|${on}`;
    };
    whenReady(map, apply);
    return () => { obsolete = true; };
  }, [map, grid, on, view, service, limit, max]);

  return null;
}
