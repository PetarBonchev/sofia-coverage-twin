// kpis/logic on the client: names, formats and the lowest districts.
import type { Service } from "../map/MapViewContext";

export type ServiceKpis = Record<string, number | null>;
export type AreaKpis = { ambulance: ServiceKpis; fire: ServiceKpis; white_spot_people: number | null;
  people_present: number; residents: number };
export type Kpis = { city: AreaKpis; districts: Record<string, AreaKpis>; headline: Record<Service, string> };
export type Cell = { a: number | null; b: number | null; diff: number | null; better: "better" | "worse" | "same" | null };
export type KpiTable = { city: Record<string, Record<string, Cell> | Cell>; districts: Record<string, Record<string, Record<string, Cell> | Cell>> };
export type Baseline = { name: string; kpis: KpiTable };
export type KpiResult = { kpis: Kpis; district_names: Record<string, { bg: string | null; en: string | null }>;
  baseline?: Baseline; data_version: string };

export const REFERENCES = ["now", "rush_hour", "empty_roads", "snow"] as const;
export type Reference = (typeof REFERENCES)[number];
/** Lowest districts shown in the results panel (starting value 5). */
export const LOWEST_COUNT = 5;

/** Rule 5: names follow the limit in use: `reached_8` → kpi.reached with 8 minutes. */
export function kpiLabel(key: string): { key: string; params: Record<string, unknown> } {
  const m = key.match(/^(reached|buildings)_(\d+(?:\.\d+)?)$/);
  if (m) return { key: `kpi.${m[1]}`, params: { min: m[2] } };
  return { key: `kpi.${key}`, params: {} };
}

export const isPercent = (key: string) => /^(reached|buildings)_/.test(key);
export const isTime = (key: string) => key.endsWith("_time_s");

/** Rule 6: percentages to 0.1, times as m:ss, people as whole numbers. */
export function formatKpi(key: string, v: number | null | undefined, lang = "en"): string {
  if (v === null || v === undefined) return "–";
  if (isPercent(key)) return `${v.toFixed(1)}%`;
  if (isTime(key)) return clock(v);
  return Math.round(v).toLocaleString(lang === "bg" ? "bg-BG" : "en-GB");
}

export function clock(s: number): string {
  const t = Math.round(Math.abs(s));
  return `${s < 0 ? "−" : ""}${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`;
}

/** A difference with its sign: +2.1 pp, −0:45, +1,200. */
export function formatDiff(key: string, d: number | null | undefined, lang = "en"): string {
  if (d === null || d === undefined) return "";
  const sign = d > 0 ? "+" : d < 0 ? "−" : "±";
  const a = Math.abs(d);
  if (isPercent(key)) return `${sign}${a.toFixed(1)} pp`;
  if (isTime(key)) return `${sign}${clock(a)}`;
  return `${sign}${Math.round(a).toLocaleString(lang === "bg" ? "bg-BG" : "en-GB")}`;
}

/** The KPI keys of a service in the spec's order, the headline first. */
export function serviceKeys(k: Kpis, svc: Service): string[] {
  const keys = Object.keys(k.city[svc]);
  return [k.headline[svc], ...keys.filter((x) => x !== k.headline[svc])];
}

/** The districts with the lowest headline KPI; on a tie the longer average time comes first.
 *  Districts without people are left out. */
export function lowestDistricts(k: Kpis, svc: Service, n = LOWEST_COUNT): { id: string; value: number }[] {
  const h = k.headline[svc];
  return Object.entries(k.districts)
    .map(([id, d]) => ({ id, value: d[svc][h], avg: d[svc].avg_time_s ?? 0 }))
    .filter((x): x is { id: string; value: number; avg: number } => x.value !== null && x.value !== undefined)
    .sort((a, b) => a.value - b.value || b.avg - a.avg || Number(a.id) - Number(b.id))
    .slice(0, n)
    .map(({ id, value }) => ({ id, value }));
}

export function districtName(r: KpiResult, id: string, lang: string, fallback: string): string {
  const n = r.district_names[id];
  return (lang === "bg" ? n?.bg ?? n?.en : n?.en ?? n?.bg) ?? fallback;
}

export function cellOf(t: KpiTable | undefined, area: "city" | string, svc: Service | null, key: string): Cell | undefined {
  if (!t) return undefined;
  const a = area === "city" ? t.city : t.districts[area];
  if (!a) return undefined;
  const v = svc ? (a[svc] as Record<string, Cell> | undefined)?.[key] : a[key];
  return v && typeof v === "object" && "diff" in v ? (v as Cell) : undefined;
}
