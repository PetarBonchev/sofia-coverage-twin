// Recommended station locations (recommend/logic): the request, the answer and what the client makes of it.
import type { Service } from "../map/MapViewContext";
import type { KpiTable } from "../results/kpis";
import type { ScenarioBody } from "../scenario/model";

export const MODES = ["add", "move", "redesign"] as const;
export type Mode = (typeof MODES)[number];
export type RecForm = { service: Service; mode: Mode; k: number; new_crews: number };
export const DEFAULT_FORM: Omit<RecForm, "service"> = { mode: "add", k: 2, new_crews: 1 };   // Input defaults
export const K_MAX = 10;
export const CREWS_MAX = 50;

export type Msg = { message_key: string; params: Record<string, string | number | boolean | null> };
export type RecSpot = { id: string; kind: string; location: [number, number]; distance_m: number; gain: number | null };
export type RecStation = { ideal_point: number | string; location: [number, number]; moves: string | null; gain: number | null;
  spots?: RecSpot[]; no_spot?: boolean };
export type RecResult = {
  objective?: string; shortlist_size?: number;
  service: Service; mode: Mode; k: number; optimal: boolean; headline: string;
  stations: RecStation[];
  before: Record<string, number | null>; after: Record<string, number | null>; after_spots?: Record<string, number | null>;
  optimiser_value: number | null;
  scenario_after: ScenarioBody; scenario_after_spots?: ScenarioBody;
  gain_order: { station: number; people: number; white_spot_removed: number }[];
  runner_ups: { ideal_point: number | string; location: [number, number]; people: number; instead_of: number | string; instead_of_people: number }[];
  kpis: KpiTable;
  text: { stations: Msg[]; summary: Msg };
  data_version: string;
};

const clamp = (n: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, Math.round(n)));
export const clampK = (k: number) => clamp(k, 1, K_MAX);
export const clampCrews = (n: number) => clamp(n, 1, CREWS_MAX);

/** The job's inputs: `k` is not used in redesign, `new_crews` only in add (Input). */
export function recommendInputs(f: RecForm, scenario: ScenarioBody): Record<string, unknown> {
  const out: Record<string, unknown> = { service: f.service, mode: f.mode, scenario };
  if (f.mode !== "redesign") out.k = clampK(f.k);
  if (f.mode === "add") out.new_crews = clampCrews(f.new_crews);
  return out;
}

/** Labels on the map and in the list: stations 1, 2, …; their real spots 1a, 1b, … best first (rule 4). */
export const stationLabel = (i: number) => String(i + 1);
export const spotLabel = (i: number, j: number) => `${i + 1}${"abcdefghij"[j] ?? j + 1}`;

/** The best real spot of each station, or null when it has none (rule 5). */
export const bestSpots = (r: RecResult) => r.stations.map((s) => s.spots?.[0] ?? null);

/** The stations the scenario gets when the recommendation is used: at the ideal points or at the best real spots. */
export function stationsToUse(r: RecResult, at: "ideal" | "spots"): ScenarioBody["stations"] {
  const s = at === "spots" && r.scenario_after_spots ? r.scenario_after_spots : r.scenario_after;
  return s.stations;
}

/** The sentence params as the translation needs them: the spot kind is a key, the place falls back to the district id. */
export function textParams(m: Msg, kind: (k: string) => string, place: (id: number | null) => string): Record<string, unknown> {
  const p: Record<string, unknown> = { ...m.params };
  if (typeof p.spot_kind === "string") p.spot_kind = kind(p.spot_kind);
  if (!p.place) p.place = place(typeof p.district_id === "number" ? p.district_id : null);
  return p;
}
