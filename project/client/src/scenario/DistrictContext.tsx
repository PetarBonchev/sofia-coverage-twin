import { useModel } from "../screens/model";
// Future districts in the scenario being edited (future-district/data): the presets on offer,
// placing, the placed ones and what the server made of them. Once a layout is chosen, the District task keeps
// placing it (rotation included) until another is chosen; a place that is already built up is refused (data rule 8).
// Clicks queue: each shows at once and joins the scenario in click order once its room check is back.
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
/** A click whose room check is not back yet. */
export type Queued = { id: number; type: A.PresetType; at: [number, number]; rotation: number };
/** The last layout chosen, placed again on the next click. */
export type LastLayout = { type: A.PresetType; rotation: number };

type Ctx = {
  presets: A.PresetInfo[] | null; mode: DistrictMode; setMode: (m: DistrictMode) => void; cancel: () => void;
  last: LastLayout | null; choose: (l: LastLayout) => void;
  /** The last click was refused: the square there is built up. */
  refused: Space | null; checking: boolean; queue: Queued[];
  selected: number | null; select: (i: number | null) => void;
  place: (at: [number, number]) => void; rotate: (i: number, deg: number) => void; remove: (i: number) => void;
  added: AddedMap | null; waiting: number[]; failed: boolean;
};
const DistrictCtx = createContext<Ctx | null>(null);

type Items = { features: { properties: A.PresetInfo }[] };
const loadPresets = () => api<Items>("GET", "/collections/presets/items?f=json&limit=50");
const checkSpace = (ring: [number, number][]) => api<Space>("POST", "/district-space", { ring });

/** `added` was made for the list `made`; keep what belongs to the districts still in `now`, at their new places in it. */
export function keepUnchanged(added: AddedMap, made: A.Addition[], now: A.Addition[]): AddedMap {
  if (made === now) return added;
  const to = new Map(made.map((a, i) => [i, now.indexOf(a)]).filter(([, j]) => j >= 0) as [number, number][]);
  const move = <T extends { addition: number }>(xs: T[]) => xs.flatMap((x) => to.has(x.addition) ? [{ ...x, addition: to.get(x.addition)! }] : []);
  return { ...added, roads: move(added.roads), gates: move(added.gates), buildings: move(added.buildings),
    notices: added.notices.flatMap((n) => to.has(n.params.addition) ? [{ ...n, params: { ...n.params, addition: to.get(n.params.addition)! } }] : []) };
}

export function DistrictProvider({ children, load = loadPresets, jobs = runsApi, pollMs = 400, space = checkSpace }: {
  children: ReactNode; load?: typeof loadPresets; jobs?: typeof runsApi; pollMs?: number; space?: typeof checkSpace }) {
  const { scenario, edit, session } = useScenario();
  const [presets, setPresets] = useState<A.PresetInfo[] | null>(null);
  const [mode, setMode] = useState<DistrictMode>(null);
  const [selected, select] = useState<number | null>(null);
  const [made, setMade] = useState<{ map: AddedMap; list: A.Addition[] } | null>(null);
  const [failed, setFailed] = useState(false);
  const [last, setLast] = useState<LastLayout | null>(null);
  const [queue, setQueue] = useState<Queued[]>([]);
  const [refused, setRefused] = useState<Space | null>(null);
  const inQueue = useRef<Queued[]>([]);
  const nextId = useRef(0);
  const line = useRef<Promise<unknown>>(Promise.resolve());
  const sessionNow = useRef(session.n);
  sessionNow.current = session.n;
  useEffect(() => {
    load().then((r) => {
      const by = new Map(r.features.map((f) => [f.properties.type, f.properties]));
      setPresets(A.PRESET_TYPES.filter((t) => by.has(t)).map((t) => by.get(t)!));
    }).catch(() => setPresets([]));
  }, [load]);
  const list = scenario.additions;
  // what the server made of them: access roads, gates and notices (rules 9-12)
  const key = JSON.stringify([list, scenario.parameters.gate_radius, useModel()?.revision]);
  // The newest list replaces the job before it at once: waiting for that one would leave the next behind a coverage run.
  const seq = useRef(0);
  useEffect(() => {
    const mine = ++seq.current;
    setFailed(false);
    if (!list.length) { setMade(null); return; }
    runJob<AddedMap>(jobs, "additions", { scenario }, () => {}, () => mine !== seq.current, pollMs)
      .then((map) => { if (map && mine === seq.current) setMade({ map, list }); })
      .catch(() => { if (mine === seq.current) setFailed(true); });
    return () => { seq.current++; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, jobs, pollMs]);
  const added = useMemo(() => made && list.length ? keepUnchanged(made.map, made.list, list) : null, [made, list]);
  /** Placed districts the server has not answered for yet. */
  const waiting = useMemo(() => list.flatMap((a, i) => a.kind === "preset" && !made?.list.includes(a) ? [i] : []), [made, list]);

  const place = useCallback((at: [number, number]) => {
    const m = mode;
    // only open ground takes a district; if the check cannot be made, the place is taken
    const room = (type: A.PresetType, rotation: number) => space(A.presetSquare(type, at, rotation)).catch(() => null);
    const shift = (q: Queued[]) => { inQueue.current = q; setQueue(q); };
    setRefused(null);
    if (m?.kind === "place") {                            // placing goes on with the same layout
      if (inQueue.current.some((q) => A.inSquare(at, q))) return;          // a double click places one
      const item: Queued = { id: nextId.current++, type: m.type, at, rotation: m.rotation };
      const from = session.n, answer = room(m.type, m.rotation);
      shift([...inQueue.current, item]);
      select(null);
      line.current = line.current.then(async () => {      // checks run side by side, districts join in click order
        const r = await answer;
        shift(inQueue.current.filter((q) => q.id !== item.id));
        if (sessionNow.current !== from) return;          // another scenario took its place meanwhile
        if (r && !r.free) setRefused(r);
        else edit((s) => ({ additions: A.placePreset(s.additions, item.type, at, item.rotation) }));
      });
    } else if (m?.kind === "move") {
      const a = list[m.index];
      if (a?.kind !== "preset") return;
      setMode(null);
      void room(a.type, a.rotation).then((r) => {
        if (r && !r.free) { setRefused(r); return; }
        edit((s) => ({ additions: A.movePreset(s.additions, s.additions.indexOf(a), at) }));
      });
    }
  }, [mode, list, edit, space, session.n]);
  const choose = useCallback((l: LastLayout) => { setLast(l); setRefused(null); setMode({ kind: "place", ...l }); }, []);
  const rotate = useCallback((i: number, deg: number) => edit({ additions: A.rotatePreset(list, i, deg) }), [list, edit]);
  const remove = useCallback((i: number) => { edit({ additions: A.removeAddition(list, i) }); select(null); }, [list, edit]);
  const cancel = useCallback(() => { setMode(null); setRefused(null); }, []);
  const ctx = useMemo(() => ({ presets, mode, setMode, cancel, last, choose, refused, checking: queue.length > 0, queue, waiting,
    selected: selected !== null && selected < list.length ? selected : null,
    select, place, rotate, remove, failed, added }),
  [presets, mode, cancel, last, choose, refused, queue, waiting, selected, list.length, place, rotate, remove, added, failed]);
  return <DistrictCtx.Provider value={ctx}>{children}</DistrictCtx.Provider>;
}

export function useDistrict(): Ctx {
  const c = useContext(DistrictCtx);
  if (!c) throw new Error("useDistrict outside DistrictProvider");
  return c;
}
