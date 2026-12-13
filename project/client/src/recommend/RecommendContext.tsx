import { useModel } from "../screens/model";
// The recommendation being asked for and its answer (recommend/logic). It answers for the scenario as it
// was when asked; a later edit marks it out of date until it is asked again.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { ApiError } from "../api/client";
import { useMapView } from "../map/MapViewContext";
import { runJob, runsApi } from "../run/runs";
import { useScenario } from "../scenario/ScenarioContext";
import type { ScenarioBody } from "../scenario/model";
import { withoutRecommended } from "../scenario/stations";
import { DEFAULT_FORM, recommendInputs, stationsToUse, type RecForm, type RecResult } from "./recommend";

/** A new recommendation replaces the last one: it is asked on the scenario without what the last one put in. */
const ownChanges = (s: ScenarioBody): ScenarioBody => ({ ...s, stations: withoutRecommended(s.stations) });

type Status = "idle" | "queued" | "running" | "done" | "failed";
type Ctx = {
  formOpen: boolean; openForm: () => void; closeForm: () => void;
  form: RecForm; setForm: (f: Partial<RecForm>) => void;
  status: Status; progress: number; result: RecResult | null; jobId: string | null; error: ApiError | null; outOfDate: boolean;
  run: () => void; runWith: (f: RecForm, patch: Partial<ScenarioBody>) => void; stop: () => void; clear: () => void; use: (at: "ideal" | "spots") => void;
  selected: number | null; select: (i: number | null) => void;
};
const RecCtx = createContext<Ctx | null>(null);

export function RecommendProvider({ children, api = runsApi, pollMs = 400 }: { children: ReactNode; api?: typeof runsApi; pollMs?: number }) {
  const { scenario, edit, session } = useScenario();
  const { service } = useMapView();
  const [formOpen, setFormOpen] = useState(false);
  const [form, setFormState] = useState<RecForm>({ service, ...DEFAULT_FORM });
  const [status, setStatus] = useState<Status>("idle");
  const [progress, setProgress] = useState(0);
  const [result, setResult] = useState<RecResult | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const lastJob = useRef<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const model = useModel();
  const revision = model?.revision ?? 0;
  const askedRevision = useRef(revision);
  useEffect(() => { if (model) setFormState(f => ({...f, k: Number(model.values.k), new_crews: Number(model.values.new_crews)})); }, [model?.values.k, model?.values.new_crews]);
  const [asked, setAsked] = useState<string | null>(null);
  const [selected, select] = useState<number | null>(null);
  const seq = useRef(0);

  const openForm = useCallback(() => {
    if (status !== "queued" && status !== "running" && !result) setFormState((f) => ({ ...f, service }));
    setFormOpen(true);
  }, [service, status, result]);
  const setForm = useCallback((f: Partial<RecForm>) => setFormState((x) => ({ ...x, ...f })), []);
  const start = useCallback((form: RecForm, whole: ScenarioBody) => {
    const scenario = ownChanges(whole);
    const mine = ++seq.current;
    setStatus("queued"); setProgress(0); setError(null); select(null);
    askedRevision.current = revision;
    setAsked(JSON.stringify(scenario));
    runJob<RecResult>(api, "recommend", recommendInputs(form, scenario), (j) => {
      if (mine !== seq.current) return;
      lastJob.current = j.job_id;
      setStatus(j.status === "done" ? "running" : j.status === "failed" ? "failed" : j.status);
      setProgress(j.progress);
    }, () => mine !== seq.current, pollMs)
      .then((r) => {
        if (mine !== seq.current || !r) return;
        setResult(r); setJobId(lastJob.current); setStatus("done"); setProgress(1); setFormOpen(false);
      })
      .catch((e) => {
        if (mine !== seq.current) return;
        setStatus("failed");
        setError(e instanceof ApiError ? e : new ApiError(422, e?.message_key ? e : { code: "server", message_key: "error.server", params: {} }));
      });
  }, [api, pollMs, revision]);
  const run = useCallback(() => start(form, scenario), [start, form, scenario]);
  /** Straight from an alert (live/logic rule 4): this request, on the scenario with these fields changed. */
  const runWith = useCallback((f: RecForm, patch: Partial<ScenarioBody>) => {
    setFormState(f); setFormOpen(true);
    start(f, { ...scenario, ...patch });
  }, [start, scenario]);
  const stop = useCallback(() => { seq.current++; setStatus(result ? "done" : "idle"); setProgress(0); }, [result]);
  const clear = useCallback(() => { seq.current++; setResult(null); setStatus("idle"); setError(null); select(null); setAsked(null); }, []);
  // a recommendation belongs to the scenario it was asked for
  useEffect(() => { if (session.n > 0) clear(); }, [session.n, clear]);
  const use = useCallback((at: "ideal" | "spots") => {
    if (!result) return;
    // the server answers with the asked changes followed by its own: keep the user's, add the new ones marked
    const askedCount = asked ? (JSON.parse(asked) as ScenarioBody).stations.length : 0;
    const added = stationsToUse(result, at).slice(askedCount).map((c) => ({ ...c, origin: "recommend" as const }));
    edit({ stations: [...withoutRecommended(scenario.stations), ...added] });
    clear();
  }, [result, edit, clear, asked, scenario.stations]);
  const outOfDate = !!result && asked !== null && (askedRevision.current !== revision || asked !== JSON.stringify(ownChanges(scenario)));
  const ctx = useMemo<Ctx>(() => ({
    formOpen, openForm, closeForm: () => setFormOpen(false), form, setForm, status, progress, result, jobId, error, outOfDate,
    run, runWith, stop, clear, use, selected, select,
  }), [formOpen, openForm, form, setForm, status, progress, result, jobId, error, outOfDate, run, runWith, stop, clear, use, selected]);
  return <RecCtx.Provider value={ctx}>{children}</RecCtx.Provider>;
}

export function useRecommend(): Ctx {
  const c = useContext(RecCtx);
  if (!c) throw new Error("useRecommend outside RecommendProvider");
  return c;
}
