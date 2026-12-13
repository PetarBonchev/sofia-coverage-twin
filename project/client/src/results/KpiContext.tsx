// The KPIs of the scenario being edited (kpis/logic), with their difference from a baseline (rule 7).
// They follow each finished coverage run; while a new one computes the old ones stay, greyed.
import { createContext, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useRun } from "../run/RunContext";
import { runJob, runsApi } from "../run/runs";
import { useScenario } from "../scenario/ScenarioContext";
import type { KpiResult, Reference } from "./kpis";

type Ctx = { result: KpiResult | null; loading: boolean; failed: boolean; baseline: Reference; setBaseline: (b: Reference) => void };
const KpiCtx = createContext<Ctx | null>(null);

export function KpiProvider({ children, api = runsApi, pollMs = 400 }: { children: ReactNode; api?: typeof runsApi; pollMs?: number }) {
  const run = useRun();
  const { scenario } = useScenario();
  const [baseline, setBaseline] = useState<Reference>("now");
  const [result, setResult] = useState<KpiResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);
  const seq = useRef(0);
  const ran = run.result;                       // a new coverage result means a new scenario state
  useEffect(() => {
    if (!ran) { seq.current++; setResult(null); setLoading(false); setFailed(false); return; }
    const mine = ++seq.current;
    setLoading(true);
    setFailed(false);
    runJob<KpiResult>(api, "kpis", { scenario, baseline }, () => {}, () => mine !== seq.current, pollMs)
      .then((r) => { if (r && mine === seq.current) setResult(r); })
      .catch(() => { if (mine === seq.current) setFailed(true); })
      .finally(() => { if (mine === seq.current) setLoading(false); });
    // the scenario is read when a run finishes; the run itself follows the scenario
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ran, baseline, api, pollMs]);
  const ctx = useMemo(() => ({ result, loading: loading || run.computing, failed, baseline, setBaseline }),
    [result, loading, run.computing, failed, baseline]);
  return <KpiCtx.Provider value={ctx}>{children}</KpiCtx.Provider>;
}

export function useKpis(): Ctx {
  const c = useContext(KpiCtx);
  if (!c) throw new Error("useKpis outside KpiProvider");
  return c;
}
