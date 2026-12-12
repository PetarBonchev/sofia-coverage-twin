// The live twin in the app (live/logic rule 5): when it shows, the 48-hour series and the alert sentence.
import { changeCount, sofiaHour, type ScenarioBody } from "../scenario/model";

export type LivePoint = { at: string; kpi: string; value: number | null; kind: "past" | "now" | "forecast" };
export type LiveAlert = {
  service: string; at: string; kpi: string; value: number; week_before: number; drop_pp: number;
  causes: Record<string, { now: string | number; before: string | number }>;
  message_key: string;
  params: { service: string; hour: string; day: "today" | "tomorrow"; kpi: string; value: number; week_before: number;
    drop_pp: number; cause: string | null; weather: string };
  recommend: { service: string; mode: "move"; k: number; scenario: { time: string; weather: string } };
};
export type LiveView = { run_at: string | null; now: string; series: Record<string, LivePoint[]>; alerts: LiveAlert[] };

/** Rule 5: the scenario is `now`: the current hour, live weather and no changes. */
export function isNow(s: ScenarioBody, now: Date = new Date()): boolean {
  return s.weather === "live" && !s.holiday && changeCount(s) === 0 && s.time.slice(0, 16) === sofiaHour(now);
}

/** The chart's frame: 24 hours back and 24 ahead of now, in milliseconds. */
export function frame(nowIso: string): [number, number] {
  const n = Date.parse(nowIso);
  return [n - 24 * 3600e3, n + 24 * 3600e3];
}

/** A y range that holds every value with a little room, on whole steps of 5 points, within 0–100. */
export function yRange(values: number[]): [number, number] {
  if (!values.length) return [0, 100];
  const lo = Math.max(0, Math.floor((Math.min(...values) - 2) / 5) * 5);
  const hi = Math.min(100, Math.ceil((Math.max(...values) + 2) / 5) * 5);
  return hi - lo < 10 ? [Math.max(0, hi - 10), Math.max(10, hi)] : [lo, hi];
}

/** The two lines: what was (past and now) and what is forecast (from now on), sharing the now point. */
export function lines(points: LivePoint[]): { past: LivePoint[]; ahead: LivePoint[] } {
  const ok = points.filter((p) => p.value !== null);
  const nowAt = ok.findIndex((p) => p.kind === "now");
  if (nowAt < 0) return { past: ok.filter((p) => p.kind === "past"), ahead: ok.filter((p) => p.kind === "forecast") };
  return { past: ok.slice(0, nowAt + 1), ahead: ok.slice(nowAt) };
}

/** The alerts for one service, the soonest first. */
export const alertsFor = (v: LiveView | null, service: string) =>
  (v?.alerts ?? []).filter((a) => a.service === service).sort((a, b) => a.at.localeCompare(b.at));
