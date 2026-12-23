import { useModel } from "../screens/model";
// Compare mode (compare/logic): A is the scenario on screen, B the one chosen in the picker. While it is on,
// the comparison follows every change to A, as the coverage run does.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { ApiError } from "../api/client";
import { scenariosApi } from "../api/scenarios";
import { runJob, runsApi } from "../run/runs";
import { useMapView } from "../map/MapViewContext";
import { useScenario } from "../scenario/ScenarioContext";
import type { SavedScenario } from "../scenario/model";
import { compareInputs, savedOrder, twinAvailable, type CompareResult, type Side } from "./compare";

type Ctx = {
  active: boolean;
  /** The map shows the comparison only in Explore, Streets; the editing tasks and other views keep their own colours. */
  onMap: boolean; open: () => void; close: () => void;
  side: Side; setSide: (s: Side) => void; saved: SavedScenario[];
  twinOk: boolean; loading: boolean; result: CompareResult | null; error: ApiError | null;
};
const NONE: Ctx = { active: false, onMap: false, open: () => {}, close: () => {}, side: { kind: "twin" }, setSide: () => {}, saved: [],
  twinOk: false, loading: false, result: null, error: null };
const CompareCtx = createContext<Ctx>(NONE);

export function CompareProvider({ children, api = runsApi, list = scenariosApi.list, pollMs = 400 }: {
  children: ReactNode; api?: typeof runsApi; list?: () => Promise<SavedScenario[]>; pollMs?: number }) {
  const { scenario } = useScenario();
  const { task, setTask, view, setView } = useMapView();
  const [active, setActive] = useState(false);
  const [side, setSide] = useState<Side>({ kind: "twin" });
  const [saved, setSaved] = useState<SavedScenario[]>([]);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<CompareResult | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const seq = useRef(0);
  const twinOk = twinAvailable(scenario);

  const open = useCallback(() => {
    if (!active) setSide(twinOk ? { kind: "twin" } : { kind: "reference", name: "now" });
    setActive(true);
    setTask("explore");
    setView("streets");
    list().then((l) => setSaved(savedOrder(l)), () => setSaved([]));
  }, [active, twinOk, list, setTask, setView]);
  const close = useCallback(() => { seq.current++; setActive(false); setResult(null); setError(null); setLoading(false); }, []);

  const key = JSON.stringify(scenario) + "|" + useModel()?.revision;
  useEffect(() => {
    if (!active) return;
    const mine = ++seq.current;
    if (side.kind === "twin" && !twinOk) { setResult(null); setError(null); setLoading(false); return; }   // rule 4
    setLoading(true); setError(null);
    runJob<CompareResult>(api, "compare", compareInputs(scenario, side), () => {}, () => mine !== seq.current, pollMs)
      .then((r) => { if (r && mine === seq.current) { setResult(r); setLoading(false); } })
      .catch((e) => {
        if (mine !== seq.current) return;
        setLoading(false); setResult(null);
        setError(e instanceof ApiError ? e : new ApiError(422, e?.message_key ? e : { code: "server", message_key: "error.server", params: {} }));
      });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active, key, side, twinOk, api, pollMs]);

  const ctx = useMemo<Ctx>(() => ({ active, onMap: active && task === "explore" && view === "streets", open, close, side, setSide, saved, twinOk, loading, result, error }),
    [active, task, view, open, close, side, saved, twinOk, loading, result, error]);
  return <CompareCtx.Provider value={ctx}>{children}</CompareCtx.Provider>;
}

export const useCompare = () => useContext(CompareCtx);
