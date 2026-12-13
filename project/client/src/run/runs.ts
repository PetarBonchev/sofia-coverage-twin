import { begin } from "./activity";
// Coverage jobs (core/api/conventions rule 5): submit, follow status and progress, read the result.
import { api } from "../api/client";
import { withPinned } from "../api/pin";
import type { ScenarioBody } from "../scenario/model";

export type JobStatus = { job_id: string; status: "queued" | "running" | "done" | "failed"; progress: number;
  data_version: string | null; error?: { code: string; message_key: string; params: Record<string, unknown> } };

export type StreetTimes = Record<string, number | null>;
export type CoverageResult = { street_chance?: Record<"ambulance" | "ambulance_long", Record<string, number>>; busy_share?: number; data_version: string; street_time_s: { ambulance: StreetTimes; fire: StreetTimes };
  weather?: string; cached?: boolean; notices?: unknown[] };

const viewer = crypto.randomUUID();
let revision = 0;
export const runsApi = {
  submit: (process: string, inputs: Record<string, unknown>) =>
    api<JobStatus>("POST", `/processes/${process}/execution`, { inputs: withPinned(inputs), viewer, revision: ++revision }),
  status: (id: string) => api<JobStatus>("GET", `/jobs/${encodeURIComponent(id)}`),
  result: <T>(id: string) => api<T>("GET", `/jobs/${encodeURIComponent(id)}/results`),
};

export const coverageInputs = (s: ScenarioBody) => ({ scenario: s });

/** Submit a job and follow it to its result (core/api/conventions rule 5). `stale()` stops listening. */
export async function runJob<T>(api: typeof runsApi, process: string, inputs: Record<string, unknown>,
  onStatus: (s: JobStatus) => void, stale: () => boolean, pollMs: number): Promise<T | null> {
  const update = begin(process);
  try {
    let job = await api.submit(process, inputs);
    while (job.status === "queued" || job.status === "running") {
      if (stale()) return null;
      update(job); onStatus(job);
      await new Promise((r) => setTimeout(r, pollMs));
      job = await api.status(job.job_id);
    }
    if (stale()) return null;
    update(job); onStatus(job);
    if (job.status === "failed") throw job.error ?? { code: "server", message_key: "error.server", params: {} };
    return await api.result<T>(job.job_id);
  } finally {
    update();
  }
}

export type AreaGrid = { chance_bps?: Record<"ambulance" | "ambulance_long", string>; width: number; height: number; cell_m: number; corners: [number, number][];
  encoding: "uint16-le-base64"; outside: number; not_reached: number; time_s: { ambulance: string; fire: string };
  data_version: string };
