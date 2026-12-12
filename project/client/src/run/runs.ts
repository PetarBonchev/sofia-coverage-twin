// Coverage jobs (core/api/conventions rule 5): submit, follow status and progress, read the result.
import { api } from "../api/client";
import type { ScenarioBody } from "../scenario/model";

export type JobStatus = { job_id: string; status: "queued" | "running" | "done" | "failed"; progress: number;
  data_version: string | null; error?: { code: string; message_key: string; params: Record<string, unknown> } };

export type StreetTimes = Record<string, number | null>;
export type CoverageResult = { data_version: string; street_time_s: { ambulance: StreetTimes; fire: StreetTimes };
  weather?: string; cached?: boolean; notices?: unknown[] };

export const runsApi = {
  submit: (process: string, inputs: Record<string, unknown>) =>
    api<JobStatus>("POST", `/processes/${process}/execution`, { inputs }),
  status: (id: string) => api<JobStatus>("GET", `/jobs/${encodeURIComponent(id)}`),
  result: <T>(id: string) => api<T>("GET", `/jobs/${encodeURIComponent(id)}/results`),
};

export const coverageInputs = (s: ScenarioBody) => ({ scenario: s });
