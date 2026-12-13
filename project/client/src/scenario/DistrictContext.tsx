import { useModel } from "../screens/model";
// Future districts in the scenario being edited (future-district/data): the presets on offer,
// placing, the placed ones and what the server made of them. Once a layout is chosen, the District task keeps
// placing it (rotation included) until another is chosen; a place that is already built up is refused (data rule 8).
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

export type Space = { built_share: number; limit: number; free: boolean };
/** The last layout chosen, placed again on the next click. */
export type LastLayout = { type: A.PresetType; rotation: number };

type Ctx = {
  presets: A.PresetInfo[] | null; mode: DistrictMode; setMode: (m: DistrictMode) => void; cancel: () => void;
  last: LastLayout | null; choose: (l: LastLayout) => void;
  /** The last click was refused: the square there is built up. */
  refused: Space | null; checking: boolean;
  selected: number | null; select: (i: number | null) => void;
  place: (at: [number, number]) => Promise<boolean>; rotate: (i: number, deg: number) => void; remove: (i: number) => void;
  added: AddedMap | null; failed: boolean;
};
const DistrictCtx = createContext<Ctx | null>(null);

type Items = { features: { properties: A.PresetInfo }[] };
const loadPresets = () => api<Items>("GET", "/collections/presets/items?f=json&limit=50");
const checkSpace = (ring: [number, number][]) => api<Space>("POST", "/district-space", { ring });

export function DistrictProvider({ children, load = loadPresets, jobs = runsApi, pollMs = 400, space = checkSpace }: {
  children: ReactNode; load?: typeof loadPresets; jobs?: typeof runsApi; pollMs?: number; space?: typeof checkSpace }) {
  const { scenario, edit } = useScenario();
  const [presets, setPresets] = useState<A.PresetInfo[] | null>(null);
  const [mode, setMode] = useState<DistrictMode>(null);
  const [selected, select] = useState<number | null>(null);
  const [added, setAdded] = useState<AddedMap | null>(null);
  const [failed, setFailed] = useState(false);
  const [last, setLast] = useState<LastLayout | null>(null);
  const [checking, setChecking] = useState(false);
  const [refused, setRefused] = useState<Space | null>(null);
  const seq = useRef(0);
  useEffect(() => {
    load().then((r) => {
      const by = new Map(r.features.map((f) => [f.properties.type, f.properties]));
      setPresets(A.PRESET_TYPES.filter((t) => by.has(t)).map((t) => by.get(t)!));
    }).catch(() => setPresets([]));
  }, [load]);
  const list = scenario.additions;
  // what the server made of them: access roads, gates and notices (rules 9-12)
  const key = JSON.stringify([list, scenario.parameters.gate_radius, useModel()?.revision]);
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
  const place = useCallback(async (at: [number, number]) => {
    const m = mode;
    const shape = m?.kind === "place" ? m : m?.kind === "move" ? list[m.index] as A.PresetAddition | undefined : undefined;
    if (!m || !shape) return false;
    // only open ground takes a district; if the check cannot be made, the place is taken
    setChecking(true);
    const room = await space(A.presetSquare(shape.type, at, shape.rotation)).catch(() => null);
    setChecking(false);
    if (room && !room.free) { setRefused(room); return false; }
    setRefused(null);
    if (m.kind === "place") {                            // placing goes on with the same layout
      edit({ additions: A.placePreset(list, m.type, at, m.rotation) });
      select(list.length);
    } else if (m.kind === "move") {
      edit({ additions: A.movePreset(list, m.index, at) });
      setMode(null);
    }
    return true;
  }, [mode, list, edit, space]);
  const choose = useCallback((l: LastLayout) => { setLast(l); setRefused(null); setMode({ kind: "place", ...l }); }, []);
  const rotate = useCallback((i: number, deg: number) => edit({ additions: A.rotatePreset(list, i, deg) }), [list, edit]);
  const remove = useCallback((i: number) => { edit({ additions: A.removeAddition(list, i) }); select(null); }, [list, edit]);
  const cancel = useCallback(() => { setMode(null); setRefused(null); }, []);
  const ctx = useMemo(() => ({ presets, mode, setMode, cancel, last, choose, refused, checking,
    selected: selected !== null && selected < list.length ? selected : null,
    select, place, rotate, remove, failed, added: list.length ? added : null }),
  [presets, mode, cancel, last, choose, refused, checking, selected, list.length, place, rotate, remove, added, failed]);
  return <DistrictCtx.Provider value={ctx}>{children}</DistrictCtx.Provider>;
}

export function useDistrict(): Ctx {
  const c = useContext(DistrictCtx);
  if (!c) throw new Error("useDistrict outside DistrictProvider");
  return c;
}
