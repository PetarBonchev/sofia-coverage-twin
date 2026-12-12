// Stations on the map and their changes in the scenario (scenarios/data `stations`).
// Placing (add, move) is a mode that a map click ends and Esc cancels (usability rule 12).
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api } from "../api/client";
import { useScenario } from "./ScenarioContext";
import * as St from "./stations";

type Row = { id: string; service: St.ServiceName; name: string; location: [number, number]; crews_total: number };
export type Mode = null | { kind: "add"; service: St.ServiceName; crews: number } | { kind: "move"; id: string } | { kind: "pick" };

type Ctx = {
  base: St.BaseStation[] | null; stations: St.Station[]; failed: boolean;
  selected: St.Station | null; select: (id: string | null) => void;
  mode: Mode; setMode: (m: Mode) => void; cancel: () => void;
  place: (location: [number, number]) => void;
  remove: (id: string) => void; setCrews: (id: string, crews: number, busy: number) => void;
  focus: { at: [number, number]; n: number } | null; focusOn: (at: [number, number]) => void;
  nameOf: (id: string) => string | null;
};
const StationsCtx = createContext<Ctx | null>(null);

const loadStations = () => api<{ stations: Row[] }>("GET", "/stations");

export function StationsProvider({ children, load = loadStations }: { children: ReactNode; load?: typeof loadStations }) {
  const { scenario, edit } = useScenario();
  const [base, setBase] = useState<St.BaseStation[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [selectedId, select] = useState<string | null>(null);
  const [mode, setMode] = useState<Mode>(null);
  const [focus, setFocus] = useState<Ctx["focus"]>(null);
  useEffect(() => {
    load().then((r) => setBase(r.stations.map((s) => ({ id: s.id, service: s.service, name: s.name, location: s.location,
      crews_total: s.crews_total })))).catch(() => setFailed(true));
  }, [load]);
  const changes = scenario.stations;
  const stations = useMemo(() => St.effectiveStations(base ?? [], changes), [base, changes]);
  const selected = stations.find((s) => s.id === selectedId) ?? null;

  const place = useCallback((at: [number, number]) => {
    if (mode?.kind === "add") {
      const next = St.addStation(changes, mode.service, at, mode.crews);
      edit({ stations: next });
      select(St.lastAddedId(next));
    } else if (mode?.kind === "move") {
      edit({ stations: St.moveStation(changes, mode.id, at) });
    }
    setMode(null);
  }, [mode, changes, edit]);
  const remove = useCallback((id: string) => {
    edit({ stations: St.removeStation(changes, id) });
    select(null);
  }, [changes, edit]);
  const setCrews = useCallback((id: string, crews: number, busy: number) =>
    edit({ stations: St.setCrews(changes, base ?? [], id, crews, busy) }), [changes, base, edit]);
  const cancel = useCallback(() => setMode(null), []);
  const focusOn = useCallback((at: [number, number]) => setFocus((f) => ({ at, n: (f?.n ?? 0) + 1 })), []);
  const nameOf = useCallback((id: string) => base?.find((s) => s.id === id)?.name ?? null, [base]);

  const ctx = useMemo<Ctx>(() => ({ base, stations, failed, selected, select, mode, setMode, cancel, place, remove,
    setCrews, focus, focusOn, nameOf }), [base, stations, failed, selected, mode, cancel, place, remove, setCrews, focus, focusOn, nameOf]);
  return <StationsCtx.Provider value={ctx}>{children}</StationsCtx.Provider>;
}

export function useStations(): Ctx {
  const c = useContext(StationsCtx);
  if (!c) throw new Error("useStations outside StationsProvider");
  return c;
}
