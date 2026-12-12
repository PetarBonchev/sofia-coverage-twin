// Incidents in the scenario being edited: placing, choosing, crews needed (scenarios/data `incidents`).
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { useScenario } from "./ScenarioContext";
import * as I from "./incidents";

export type IncidentMode = null | { kind: "add"; ambulance: number; fire: number } | { kind: "move"; index: number };
type Ctx = {
  mode: IncidentMode; setMode: (m: IncidentMode) => void; cancel: () => void;
  selected: number | null; select: (i: number | null) => void;
  place: (at: [number, number]) => void; setNeeds: (i: number, ambulance: number, fire: number) => void; remove: (i: number) => void;
};
const IncidentsCtx = createContext<Ctx | null>(null);

export function IncidentsProvider({ children }: { children: ReactNode }) {
  const { scenario, edit } = useScenario();
  const [mode, setMode] = useState<IncidentMode>(null);
  const [selected, select] = useState<number | null>(null);
  const list = scenario.incidents;
  const place = useCallback((at: [number, number]) => {
    if (mode?.kind === "add") {
      edit({ incidents: I.addIncident(list, at, mode.ambulance, mode.fire) });
      select(list.length);
    } else if (mode?.kind === "move") edit({ incidents: I.moveIncident(list, mode.index, at) });
    setMode(null);
  }, [mode, list, edit]);
  const setNeeds = useCallback((i: number, a: number, f: number) => edit({ incidents: I.setNeeds(list, i, a, f) }), [list, edit]);
  const remove = useCallback((i: number) => { edit({ incidents: I.removeIncident(list, i) }); select(null); }, [list, edit]);
  const cancel = useCallback(() => setMode(null), []);
  const ctx = useMemo(() => ({ mode, setMode, cancel, selected: selected !== null && selected < list.length ? selected : null,
    select, place, setNeeds, remove }), [mode, cancel, selected, list.length, place, setNeeds, remove]);
  return <IncidentsCtx.Provider value={ctx}>{children}</IncidentsCtx.Provider>;
}

export function useIncidents(): Ctx {
  const c = useContext(IncidentsCtx);
  if (!c) throw new Error("useIncidents outside IncidentsProvider");
  return c;
}
