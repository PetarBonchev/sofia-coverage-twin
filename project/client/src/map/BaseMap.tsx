import { useContext, useEffect, useRef } from "react";
import "maplibre-gl/dist/maplibre-gl.css";
import { MapContext } from "./MapContext";
import { baseStyle, SOFIA } from "./style";

/** Absolute: MapLibre fetches tiles in a web worker, which cannot resolve "/tiles". */
export const tilesBase = () => new URL("/tiles", window.location.href).href;

/** The flat map (core/view/map rule 1). Without WebGL (tests) the canvas stays empty. */
export function BaseMap({ dataVersion }: { dataVersion?: string | null }) {
  const ref = useRef<HTMLDivElement>(null);
  const { setMap } = useContext(MapContext);
  useEffect(() => {
    if (!ref.current) return;
    let map: import("maplibre-gl").Map | null = null;
    let gone = false;
    import("maplibre-gl").then(({ Map }) => {
      if (gone || !ref.current) return;
      try {
        map = new Map({
          container: ref.current, style: baseStyle(tilesBase(), dataVersion), center: SOFIA.center, zoom: SOFIA.zoom,
          attributionControl: { compact: true, customAttribution: "© OpenStreetMap contributors" },
        });
      } catch {
        return;                                  // no WebGL
      }
      (window as unknown as { __sctMap?: unknown }).__sctMap = map;
      setMap(map);
    }).catch(() => {});                          // MapLibre cannot load here (tests)
    return () => {
      gone = true;
      setMap(null);
      map?.remove();
    };
  }, [dataVersion, setMap]);
  return <div ref={ref} className="map-canvas" data-testid="map-canvas" />;
}
