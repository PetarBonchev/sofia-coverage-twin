// 3D past VIEW_3D.zoom (core/view/map rule 2) can be switched off: the map then stays flat at every zoom,
// which helps when picking a single street. On by default; remembered in the browser.
import { useEffect, useState } from "react";
import type { Map as MapLibreMap } from "maplibre-gl";
import { VIEW_3D } from "./style";

const KEY = "sct.3d";
const EVENT = "sct-3d";
const LAYERS_3D = ["building-edges", "buildings-3d", "roof-edges", "tree-trunks", "tree-crowns"];

export const is3d = () => localStorage.getItem(KEY) !== "false";

export function set3d(on: boolean) {
  localStorage.setItem(KEY, String(on));
  window.dispatchEvent(new Event(EVENT));
}

export function on3dChange(f: () => void): () => void {
  window.addEventListener(EVENT, f);
  return () => window.removeEventListener(EVENT, f);
}

export function use3d(): [boolean, (on: boolean) => void] {
  const [on, setOn] = useState(is3d);
  useEffect(() => on3dChange(() => setOn(is3d())), []);
  return [on, set3d];
}

/** The pitch for a zoom: tilted past VIEW_3D.zoom while 3D is on, flat otherwise. */
export const pitchAt = (zoom: number) => (is3d() && zoom >= VIEW_3D.zoom ? VIEW_3D.pitch : 0);

/** Off: the 3D layers go and the flat building footprints stay at every zoom. */
export function apply3d(map: MapLibreMap, on = is3d()) {
  for (const id of LAYERS_3D) if (map.getLayer(id)) map.setLayoutProperty(id, "visibility", on ? "visible" : "none");
  if (map.getLayer("buildings")) map.setLayerZoomRange("buildings", 13, on ? VIEW_3D.zoom : 24);
}
