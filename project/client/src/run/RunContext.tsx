import { useModel } from "../screens/model";
import { begin } from "./activity";
// The coverage result of the scenario being edited (usability rules 2 and 8).
// Start on Run or the first edit. Follow later edits and undo.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { ApiError } from "../api/client";
import { useScenario } from "../scenario/ScenarioContext";
import { coverageInputs, runsApi, type CoverageResult } from "./runs";

export type RunState = {
  status: "idle" | "queued" | "running" | "done" | "failed";
  progress: number;
  result: CoverageResult | null;            // the last finished result; stays while a new one computes
  error: ApiError | null;
  computing: boolean;
  run: () => void;
};

const RunCtx = createContext<RunState | null>(null);
export const POLL_MS = 150;

export function RunProvider({ children, api = runsApi, pollMs = POLL_MS }: { children: ReactNode; api?: typeof runsApi; pollMs?: number }) {
  const { scenario, canUndo, session } = useScenario();
  const [status, setStatus] = useState<RunState["status"]>("idle");
  const [progress, setProgress] = useState(0);
  const [result, setResult] = useState<CoverageResult | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const revision = useModel()?.revision ?? 0;
  const [wanted, setWanted] = useState(false);
  const seq = useRef(0);
  const shown = useRef(session.n);

  const start = useCallback(async (body: typeof scenario) => {
    const update = begin("coverage");
    const mine = ++seq.current;                     // a newer run makes an older one stop listening
    setStatus("queued");
    setProgress(0);
    setError(null);
    const stale = () => mine !== seq.current;
    try {
      let job = await api.submit("coverage", coverageInputs(body));
      while (job.status === "queued" || job.status === "running") {
        if (stale()) return;
        update(job);
        setStatus(job.status);
        setProgress(job.progress);
        await new Promise((r) => setTimeout(r, pollMs));
        job = await api.status(job.job_id);
      }
      if (stale()) return;
      if (job.status === "failed") {
        setStatus("failed");
        setError(new ApiError(422, job.error ?? { code: "server", message_key: "error.server", params: {} }));
        return;
      }
      update(job);
      const r = await api.result<CoverageResult>(job.job_id);
      if (stale()) return;
      setResult(r);
      setProgress(1);
      setStatus("done");
    } catch (e) {
      if (stale()) return;
      setStatus("failed");
      setError(e instanceof ApiError ? e : new ApiError(0, { code: "network", message_key: "error.network", params: {} }));
    } finally { update(); }
  }, [api, pollMs]);

  // once asked for, the result follows the scenario
  useEffect(() => {
    if (session.n !== shown.current) {              // another scenario: the old result does not belong to it
      shown.current = session.n;
      seq.current++;
      setResult(null);
      setStatus("idle");
      setProgress(0);
      setError(null);
      if (session.kind === "new") { setWanted(false); return; }   // a new scenario starts like the app: on Run or the first edit
    }
    if (wanted) void start(scenario);
    else if (canUndo) setWanted(true);
  }, [wanted, canUndo, scenario, start, session, revision]);

  const run = useCallback(() => {
    if (wanted) void start(scenario);
    else setWanted(true);
  }, [wanted, scenario, start]);

  const ctx = useMemo<RunState>(() => ({
    status, progress, result, error, computing: status === "queued" || status === "running", run,
  }), [status, progress, result, error, run]);
  return <RunCtx.Provider value={ctx}>{children}</RunCtx.Provider>;
}

export function useRun(): RunState {
  const c = useContext(RunCtx);
  if (!c) throw new Error("useRun outside RunProvider");
  return c;
}
