// Comparing two scenarios (compare/logic) on the client: what B is, the request, and the difference colours.
import type { KpiTable } from "../results/kpis";
import { changeCount, type ScenarioBody, type SavedScenario } from "../scenario/model";
import type { StreetTimes } from "../run/runs";

export const REFERENCE_NAMES = ["now", "rush_hour", "empty_roads", "snow"] as const;
export type Side = { kind: "twin" } | { kind: "reference"; name: (typeof REFERENCE_NAMES)[number] } | { kind: "saved"; id: string };

export type WhiteSpotChange = { id: number | string; location: [number, number]; people: number };
export type CompareResult = {
  data_version: string; data_version_a: string; data_version_b: string;
  scenario_a: ScenarioBody; scenario_b: ScenarioBody;
  kpis: KpiTable; headline: Record<string, string>;
  street_diff_s: { ambulance: StreetTimes; fire: StreetTimes };
  point_diff_s?: { ambulance: StreetTimes; fire: StreetTimes };
  white_spots: { entered: WhiteSpotChange[]; left: WhiteSpotChange[]; entered_people: number; left_people: number };
};

/** Rule 4: the twin equals A when A has no changes, so it cannot be chosen. */
export const twinAvailable = (a: ScenarioBody) => changeCount(a) > 0;

/** The value of a side in the B picker and back. */
export const sideKey = (s: Side) => (s.kind === "twin" ? "twin" : s.kind === "reference" ? `ref:${s.name}` : `saved:${s.id}`);
export function sideOf(key: string): Side {
  if (key.startsWith("ref:")) return { kind: "reference", name: key.slice(4) as (typeof REFERENCE_NAMES)[number] };
  if (key.startsWith("saved:")) return { kind: "saved", id: key.slice(6) };
  return { kind: "twin" };
}

/** The job's inputs: A is the scenario on screen; B is the twin, a reference or a saved scenario. */
export function compareInputs(a: ScenarioBody, b: Side): Record<string, unknown> {
  return { a: { scenario: a }, b: b.kind === "twin" ? "twin" : b.kind === "reference" ? { reference: b.name } : { scenario_id: b.id } };
}

/** Saved scenarios marked as references come first in the picker (rule 5), then the others, newest first. */
export function savedOrder(list: SavedScenario[]): SavedScenario[] {
  return [...list].sort((x, y) => Number(y.is_reference) - Number(x.is_reference) || y.created_at.localeCompare(x.created_at));
}

// core/view/style rule 8: a diverging scale from #5E3C99 (faster) through #F2F2F2 (no change) to #E66101 (slower)
import { map as palette } from "../style/tokens";
export const [FASTER, SAME, SLOWER] = palette.compareStops;
/** Starting values: differences within ±SAME_S count as no change; the scale is full at ±FULL_S. */
export const SAME_S = 10;
export const FULL_S = 300;
/** The legend's stops, in seconds (A − B). */
export const LEGEND_S = [-FULL_S, -FULL_S / 2, 0, FULL_S / 2, FULL_S];

const rgb = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const hex = (c: number[]) => "#" + c.map((v) => Math.round(v).toString(16).padStart(2, "0")).join("").toUpperCase();
const mix = (a: string, b: string, t: number) => { const x = rgb(a), y = rgb(b); return hex(x.map((v, i) => v + (y[i] - v) * t)); };

/** The colour of a time difference A − B in seconds; null (only in one of the two) has none. */
export function diffColour(d: number | null | undefined): string | null {
  if (d === null || d === undefined) return null;
  if (Math.abs(d) <= SAME_S) return SAME;
  const t = Math.min(1, (Math.abs(d) - SAME_S) / (FULL_S - SAME_S));
  return mix(SAME, d < 0 ? FASTER : SLOWER, 0.25 + 0.75 * t);
}

export function diffColours(diffs: StreetTimes): [number, string][] {
  const out: [number, string][] = [];
  for (const [id, d] of Object.entries(diffs)) {
    const c = diffColour(d);
    if (c) out.push([Number(id), c]);
  }
  return out;
}
