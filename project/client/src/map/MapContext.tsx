import { createContext, useContext } from "react";
import type { Map as MapLibreMap } from "maplibre-gl";

export const MapContext = createContext<{ map: MapLibreMap | null; setMap: (m: MapLibreMap | null) => void }>({
  map: null, setMap: () => {},
});

export const useMap = () => useContext(MapContext).map;

/** Run `fn` now if the style is ready, else on the next `idle` ("load" fires only once).
 * Returns a cancel for effects: a waiting `fn` would otherwise run after a newer one and put old data back. */
export function whenReady(map: MapLibreMap, fn: () => void) {
  let on = true;
  if (map.isStyleLoaded()) fn();
  else map.once("idle", () => { if (on) fn(); });
  return () => { on = false; };
}
