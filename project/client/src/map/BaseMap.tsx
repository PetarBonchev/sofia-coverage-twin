import { useContext, useEffect, useRef } from "react";
import "maplibre-gl/dist/maplibre-gl.css";
import { MapContext } from "./MapContext";
import { baseStyle, SOFIA } from "./style";
import { apply3d, on3dChange, pitchAt } from "./view3d";
import { busy } from "../run/activity";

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
    let tiltFrame = 0;
    let tiles: ReturnType<typeof busy> | null = null;
    let stop3d = () => {};
    import("maplibre-gl").then(({ Map }) => {
      if (gone || !ref.current) return;
      try {
        map = new Map({
          maxPitch: 60, container: ref.current, style: baseStyle(tilesBase(), dataVersion), center: SOFIA.center, zoom: SOFIA.zoom,
          attributionControl: { compact: true, customAttribution: "© OpenStreetMap contributors" },
        });
      } catch {
        return;                                  // no WebGL
      }
      // rule 2: past the 3D zoom the map tilts; back below it, it lies flat again
      // Never ease from inside MapLibre's own end events: easeTo first stops the running ease, which
      // fires those events again, and the nested easeTo orphans a render frame. That frame later throws
      // "_onEaseFrame is not a function" and leaves the render queue stuck, so the map stops drawing and
      // dragging. Tilt one frame after the camera comes to rest instead.
      const m = map;
      const tilt = () => {
        cancelAnimationFrame(tiltFrame);
        tiltFrame = requestAnimationFrame(() => {
          if (gone || m.isMoving()) return;      // the next moveend tilts
          const want = pitchAt(m.getZoom());
          if (Math.abs(want - m.getPitch()) > 0.1) m.easeTo({ pitch: want, duration: 600 });
        });
      };
      m.on("moveend", tilt);
      // tiles that take a moment show as "Loading map" with the other loading work
      tiles = busy("busy_map", 400);
      m.on("dataloading", tiles.start);
      m.on("idle", tiles.stop);
      // the 3D switch (view3d): layers and pitch follow it at once
      stop3d = on3dChange(() => { apply3d(m); tilt(); });
      // the attribution starts closed as its (i), so it never covers the action bar
      m.once("load", () => {
        m.getContainer().querySelector(".maplibregl-ctrl-attrib")?.classList.remove("maplibregl-compact-show");
        apply3d(m);
      });
      (window as unknown as { __sctMap?: unknown }).__sctMap = map;
      setMap(map);
    }).catch(() => {});                          // MapLibre cannot load here (tests)
    return () => {
      gone = true;
      tiles?.stop();
      cancelAnimationFrame(tiltFrame);
      stop3d();
      setMap(null);
      map?.remove();
      delete (window as unknown as { __sctMap?: unknown }).__sctMap;
    };
  }, [dataVersion, setMap]);
  return <div ref={ref} className="map-canvas" data-testid="map-canvas" />;
}
