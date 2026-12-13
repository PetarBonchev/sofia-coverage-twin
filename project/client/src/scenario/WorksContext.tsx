// Works in the scenario being edited. In the Works task picking is always on: a click closes a street as the draft
// says (closed by default, both directions) and a click on a street with works opens it again.
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { useScenario } from "./ScenarioContext";
import * as W from "./works";

type Ctx = {
  picking: boolean; setPicking: (on: boolean) => void;
  selected: number | null; select: (i: number | null) => void;
  segments: Record<number, W.Segment>; remember: (s: W.Segment[]) => void;
  pick: (seg: W.Segment, reverse: W.Segment | null) => void;
  setState: (i: number, s: W.WorksState) => void; setDirection: (i: number, d: "both" | "one", id: number) => void;
  remove: (i: number) => void;
  draft: W.WorksDraft; setDraft: (d: W.WorksDraft) => void;
};
const WorksCtx = createContext<Ctx | null>(null);

export function WorksProvider({ children }: { children: ReactNode }) {
  const { scenario, edit } = useScenario();
  const [picking, setPicking] = useState(false);
  const [selected, select] = useState<number | null>(null);
  const [segments, setSegments] = useState<Record<number, W.Segment>>({});
  const [draft, setDraft] = useState<W.WorksDraft>({ state: "full", direction: "both" });
  const works = scenario.works;
  const remember = useCallback((s: W.Segment[]) => setSegments((have) => {
    const next = { ...have };
    for (const x of s) next[x.id] = x;
    return next;
  }), []);
  const pick = useCallback((seg: W.Segment, reverse: W.Segment | null) => {
    remember(reverse ? [seg, reverse] : [seg]);
    const r = W.toggleWorks(works, seg, reverse, draft);
    edit({ works: r.works });
    select(r.index);
  }, [works, edit, remember, draft]);
  const setState = useCallback((i: number, s: W.WorksState) => edit({ works: W.setState(works, i, s) }), [works, edit]);
  const setDirection = useCallback((i: number, d: "both" | "one", id: number) => edit({ works: W.setDirection(works, i, d, id) }), [works, edit]);
  const remove = useCallback((i: number) => { edit({ works: W.removeWorks(works, i) }); select(null); }, [works, edit]);
  const ctx = useMemo(() => ({ picking, setPicking, selected: selected !== null && selected < works.length ? selected : null,
    select, segments, remember, pick, setState, setDirection, remove, draft, setDraft }),
  [picking, selected, works.length, segments, remember, pick, setState, setDirection, remove, draft]);
  return <WorksCtx.Provider value={ctx}>{children}</WorksCtx.Provider>;
}

export function useWorks(): Ctx {
  const c = useContext(WorksCtx);
  if (!c) throw new Error("useWorks outside WorksProvider");
  return c;
}
