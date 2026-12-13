// Future districts in the scenario being edited (future-district/data): the presets on offer,
// placing (a mode a map click ends), the placed ones and what the server made of them.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api } from "../api/client";
import { runJob, runsApi } from "../run/runs";
import { useScenario } from "./ScenarioContext";
import * as A from "./additions";

export type DistrictMode = null | { kind: "choose" } | { kind: "place"; type: A.PresetType; rotation: number } | { kind: "move"; index: number };
export type AddedMap = { roads: { addition: number; road_type: string; link: boolean; line: [number, number][] }[];
  gates: { addition: number; gate: number; lon: number; lat: number; connected: boolean }[];
  buildings: { addition: number; building_type: string; footprint_m2?: number; levels?: number; location: [number, number] }[];
  notices: { code: string; message_key: string; params: Record<string, number> }[] };

type Ctx = {
  presets: A.PresetInfo[] | null; mode: DistrictMode; setMode: (m: DistrictMode) => void; cancel: () => void;
  selected: number | null; select: (i: number | null) => void;
  place: (at: [number, number]) => void; rotate: (i: number, deg: number) => void; remove: (i: number) => void;
  added: AddedMap | null; failed: boolean;
};
const DistrictCtx = createContext<Ctx | null>(null);

type Items = { features: { properties: A.PresetInfo }[] };
const loadPresets = () => api<Items>("GET", "/collections/presets/items?f=json&limit=50");

export function DistrictProvider({ children, load = loadPresets, jobs = runsApi, pollMs = 400 }: {
  children: ReactNode; load?: typeof loadPresets; jobs?: typeof runsApi; pollMs?: number }) {
  const { scenario, edit } = useScenario();
  const [presets, setPresets] = useState<A.PresetInfo[] | null>(null);
  const [mode, setMode] = useState<DistrictMode>(null);
  const [selected, select] = useState<number | null>(null);
  const [added, setAdded] = useState<AddedMap | null>(null);
  const [failed, setFailed] = useState(false);
  const seq = useRef(0);
  useEffect(() => {
    load().then((r) => {
      const by = new Map(r.features.map((f) => [f.properties.type, f.properties]));
      setPresets(A.PRESET_TYPES.filter((t) => by.has(t)).map((t) => by.get(t)!));
    }).catch(() => setPresets([]));
  }, [load]);
  const list = scenario.additions;
  // what the server made of them: access roads, gates and notices (rules 9-12)
  const key = JSON.stringify([list, scenario.parameters.gate_radius]);
  useEffect(() => {
    const mine = ++seq.current;
    setAdded(null);
    setFailed(false);
    if (!list.length) return;
    runJob<AddedMap>(jobs, "additions", { scenario }, () => {}, () => mine !== seq.current, pollMs)
      .then((r) => { if (r && mine === seq.current) setAdded(r); })
      .catch(() => { if (mine === seq.current) setFailed(true); });
    return () => { seq.current++; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, jobs, pollMs]);
  const place = useCallback((at: [number, number]) => {
    if (mode?.kind === "place") {
      edit({ additions: A.placePreset(list, mode.type, at, mode.rotation) });
      select(list.length);
    } else if (mode?.kind === "move") edit({ additions: A.movePreset(list, mode.index, at) });
    setMode(null);
  }, [mode, list, edit]);
  const rotate = useCallback((i: number, deg: number) => edit({ additions: A.rotatePreset(list, i, deg) }), [list, edit]);
  const remove = useCallback((i: number) => { edit({ additions: A.removeAddition(list, i) }); select(null); }, [list, edit]);
  const cancel = useCallback(() => setMode(null), []);
  const ctx = useMemo(() => ({ presets, mode, setMode, cancel, selected: selected !== null && selected < list.length ? selected : null,
    select, place, rotate, remove, failed, added: list.length ? added : null }),
  [presets, mode, cancel, selected, list.length, place, rotate, remove, added, failed]);
  return <DistrictCtx.Provider value={ctx}>{children}</DistrictCtx.Provider>;
}

export function useDistrict(): Ctx {
  const c = useContext(DistrictCtx);
  if (!c) throw new Error("useDistrict outside DistrictProvider");
  return c;
}
