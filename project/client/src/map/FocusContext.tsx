// "Show it on the map" (core/view/layout rule 2: clicking a change shows it on the map).
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useMap } from "./MapContext";

type Ctx = { focus: { at: [number, number]; n: number } | null; focusOn: (at: [number, number]) => void };
const FocusCtx = createContext<Ctx>({ focus: null, focusOn: () => {} });

export function FocusProvider({ children }: { children: ReactNode }) {
  const [focus, setFocus] = useState<Ctx["focus"]>(null);
  const focusOn = useCallback((at: [number, number]) => setFocus((f) => ({ at, n: (f?.n ?? 0) + 1 })), []);
  const ctx = useMemo(() => ({ focus, focusOn }), [focus, focusOn]);
  return <FocusCtx.Provider value={ctx}>{children}</FocusCtx.Provider>;
}

export const useFocus = () => useContext(FocusCtx);

/** Moves the map to each new focus. */
export function MapFocus() {
  const map = useMap();
  const { focus } = useFocus();
  useEffect(() => {
    if (map && focus) map.easeTo({ center: focus.at, zoom: Math.max(map.getZoom(), 15) });
  }, [map, focus]);
  return null;
}
