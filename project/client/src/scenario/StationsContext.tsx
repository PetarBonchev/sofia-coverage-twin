import { useModel } from "../screens/model";
// Stations on the map and their changes in the scenario (scenarios/data `stations`).
// In the Stations task adding is always on: a map click adds a station with the chosen service and crews.
// Moving is a mode that a map click ends and Esc cancels (usability rule 12).
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api } from "../api/client";
import { useScenario } from "./ScenarioContext";
import * as St from "./stations";

type Row = { id: string; service: St.ServiceName; name: string; location: [number, number]; crews_total: number };
export type Mode = null | { kind: "add"; service: St.ServiceName; crews: number } | { kind: "move"; id: string } | { kind: "pick" };

export type Draft = { service: St.ServiceName; crews: number };

type Ctx = {
  base: St.BaseStation[] | null; stations: St.Station[]; failed: boolean;
  selected: St.Station | null; select: (id: string | null) => void;
  mode: Mode; setMode: (m: Mode) => void; cancel: () => void;
  /** Service and crews of the next station added; kept between placements. */
  draft: Draft; setDraft: (d: Draft) => void;
  place: (location: [number, number]) => void;
  remove: (id: string) => void; setCrews: (id: string, crews: number, busy: number) => void;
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
  const [draft, setDraft] = useState<Draft>({ service: "ambulance", crews: 2 });
  const model = useModel();
  const revision = model?.revision;
  useEffect(() => { if (model) setDraft(d => ({ ...d, crews: Number(model.values.crews_total_default) })); }, [model?.values.crews_total_default]);
  useEffect(() => {
    load().then((r) => setBase(r.stations.map((s) => ({ id: s.id, service: s.service, name: s.name, location: s.location,
      crews_total: s.crews_total })))).catch(() => setFailed(true));
  }, [load, revision]);
  const changes = scenario.stations;
  const stations = useMemo(() => St.effectiveStations(base ?? [], changes), [base, changes]);
  const selected = stations.find((s) => s.id === selectedId) ?? null;

  const place = useCallback((at: [number, number]) => {
    if (mode?.kind === "add") {                  // adding stays on, so several stations go down in a row
      edit({ stations: St.addStation(changes, draft.service, at, draft.crews) });
      return;
    }
    if (mode?.kind === "move") edit({ stations: St.moveStation(changes, mode.id, at) });
    setMode(null);
  }, [mode, changes, edit, draft]);
  const remove = useCallback((id: string) => {
    edit({ stations: St.removeStation(changes, id) });
    select(null);
  }, [changes, edit]);
  const setCrews = useCallback((id: string, crews: number, busy: number) =>
    edit({ stations: St.setCrews(changes, base ?? [], id, crews, busy) }), [changes, base, edit]);
  const cancel = useCallback(() => setMode(null), []);
  const nameOf = useCallback((id: string) => base?.find((s) => s.id === id)?.name ?? null, [base]);

  const ctx = useMemo<Ctx>(() => ({ base, stations, failed, selected, select, mode, setMode, cancel, draft, setDraft, place, remove,
    setCrews, nameOf }), [base, stations, failed, selected, mode, cancel, draft, place, remove, setCrews, nameOf]);
  return <StationsCtx.Provider value={ctx}>{children}</StationsCtx.Provider>;
}

export function useStations(): Ctx {
  const c = useContext(StationsCtx);
  if (!c) throw new Error("useStations outside StationsProvider");
  return c;
}
