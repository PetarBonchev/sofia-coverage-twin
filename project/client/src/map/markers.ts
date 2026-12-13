// HTML markers kept in step with a list of items; React content goes in with createPortal.
import { useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";

export function useMarkers(map: maplibregl.Map | null, items: { key: string; at: [number, number] }[], cls: string) {
  const markers = useRef(new Map<string, { m: maplibregl.Marker; el: HTMLDivElement }>());
  const [, rerender] = useState(0);
  const sig = items.map((x) => `${x.key}@${x.at.join(",")}`).join("|");
  useEffect(() => {
    if (!map) return;
    const have = markers.current;
    const want = new Set(items.map((x) => x.key));
    for (const [k, { m }] of have) if (!want.has(k)) { m.remove(); have.delete(k); }
    for (const x of items) {
      const got = have.get(x.key);
      if (got) got.m.setLngLat(x.at);
      else {
        const el = document.createElement("div");
        el.className = cls;
        have.set(x.key, { m: new maplibregl.Marker({ element: el }).setLngLat(x.at).addTo(map), el });
      }
    }
    rerender((n) => n + 1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, sig, cls]);
  useEffect(() => () => { for (const { m } of markers.current.values()) m.remove(); markers.current.clear(); }, [map]);
  return markers.current;
}
