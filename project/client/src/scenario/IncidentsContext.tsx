// Incidents in the scenario being edited: placing, choosing, crews needed (scenarios/data `incidents`).
// In the Incident task adding is always on: a map click adds an incident needing the crews in the draft.
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { useScenario } from "./ScenarioContext";
import * as I from "./incidents";

export type IncidentMode = null | { kind: "add" } | { kind: "move"; index: number };
export type Needs = { ambulance: number; fire: number };
type Ctx = {
  /** Crews the next incident needs; kept between placements. */
  draft: Needs; setDraft: (d: Needs) => void;
  mode: IncidentMode; setMode: (m: IncidentMode) => void; cancel: () => void;
  selected: number | null; select: (i: number | null) => void;
  place: (at: [number, number]) => void; setNeeds: (i: number, ambulance: number, fire: number) => void; remove: (i: number) => void;
};
const IncidentsCtx = createContext<Ctx | null>(null);

export function IncidentsProvider({ children }: { children: ReactNode }) {
  const { scenario, edit } = useScenario();
  const [mode, setMode] = useState<IncidentMode>(null);
  const [draft, setDraft] = useState<Needs>({ ambulance: 1, fire: 0 });
  const [selected, select] = useState<number | null>(null);
  const list = scenario.incidents;
  const place = useCallback((at: [number, number]) => {
    if (mode?.kind === "add") {                  // adding stays on
      edit({ incidents: I.addIncident(list, at, draft.ambulance, draft.fire) });
      return;
    }
    if (mode?.kind === "move") edit({ incidents: I.moveIncident(list, mode.index, at) });
    setMode(null);
  }, [mode, list, edit, draft]);
  const setNeeds = useCallback((i: number, a: number, f: number) => edit({ incidents: I.setNeeds(list, i, a, f) }), [list, edit]);
  const remove = useCallback((i: number) => { edit({ incidents: I.removeIncident(list, i) }); select(null); }, [list, edit]);
  const cancel = useCallback(() => setMode(null), []);
  const ctx = useMemo(() => ({ draft, setDraft, mode, setMode, cancel, selected: selected !== null && selected < list.length ? selected : null,
    select, place, setNeeds, remove }), [draft, mode, cancel, selected, list.length, place, setNeeds, remove]);
  return <IncidentsCtx.Provider value={ctx}>{children}</IncidentsCtx.Provider>;
}

export function useIncidents(): Ctx {
  const c = useContext(IncidentsCtx);
  if (!c) throw new Error("useIncidents outside IncidentsProvider");
  return c;
}
