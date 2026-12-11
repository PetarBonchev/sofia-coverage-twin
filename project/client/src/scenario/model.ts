// The scenario as the client edits it (scenarios/data).
import { clock, dateText, type Lang } from "../ui/format";

export const WEATHER = ["live", "clear", "rain", "heavy_rain", "snow", "ice", "fog"] as const;
export type Weather = (typeof WEATHER)[number];

export type Works = { segment: number; state: "partial" | "full"; direction: "both" | "one" };
export type StationChange = {
  kind: "add" | "move" | "remove" | "crews"; id?: string | null; service?: string | null;
  location?: [number, number] | null; crews?: number | null; busy?: number;
};
export type Incident = { location: [number, number]; ambulance: number; fire: number };

export type ScenarioBody = {
  time: string;            // Sofia local time "YYYY-MM-DDTHH:00"
  holiday: boolean;
  weather: Weather;
  works: Works[];
  stations: StationChange[];
  additions: Record<string, unknown>[];
  incidents: Incident[];
  parameters: Record<string, unknown>;
};

export type SavedScenario = {
  id: string; name: string | null; data_version: string; scenario: ScenarioBody & { time: string };
  is_reference: boolean; created_at: string;
};

/** The current hour in Sofia as "YYYY-MM-DDTHH:00". */
export function sofiaHour(now: Date = new Date()): string {
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-GB", {
    timeZone: "Europe/Sofia", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", hourCycle: "h23",
  }).formatToParts(now).map((x) => [x.type, x.value]));
  return `${p.year}-${p.month}-${p.day}T${p.hour}:00`;
}

/** Every field has a default, so an empty scenario is valid. */
export function emptyScenario(now: Date = new Date()): ScenarioBody {
  return { time: sofiaHour(now), holiday: false, weather: "live", works: [], stations: [], additions: [],
    incidents: [], parameters: {} };
}

/** A saved scenario from the server (time with offset) → the edited form. */
export function fromSaved(s: ScenarioBody): ScenarioBody {
  return { ...emptyScenario(), ...s, time: s.time.slice(0, 13) + ":00" };
}

export function changeCount(s: ScenarioBody): number {
  return s.works.length + s.stations.length + s.additions.length + s.incidents.length
    + Object.keys(s.parameters).length;
}

/** scenarios/data rule 1 (shown as workday / weekend / holiday). */
export function dayKind(s: ScenarioBody): "workday" | "weekend" | "holiday" {
  if (s.holiday) return "holiday";
  const [y, m, d] = s.time.slice(0, 10).split("-").map(Number);
  const wd = new Date(Date.UTC(y, m - 1, d)).getUTCDay();
  return wd === 0 || wd === 6 ? "weekend" : "workday";
}

export function timeText(s: ScenarioBody, lang: Lang): string {
  const [y, m, d] = s.time.slice(0, 10).split("-").map(Number);
  return `${dateText(y, m, d, lang)}, ${clock(Number(s.time.slice(11, 13)), 0)}`;
}

export type Row =
  | { kind: "time" } | { kind: "weather" }
  | { kind: "works"; index: number } | { kind: "station"; index: number }
  | { kind: "incident"; index: number } | { kind: "addition"; index: number } | { kind: "parameter"; name: string };

/** Layout rule 2: time, weather, then every change. */
export function rows(s: ScenarioBody): Row[] {
  return [
    { kind: "time" }, { kind: "weather" },
    ...s.stations.map((_, index) => ({ kind: "station" as const, index })),
    ...s.works.map((_, index) => ({ kind: "works" as const, index })),
    ...s.additions.map((_, index) => ({ kind: "addition" as const, index })),
    ...s.incidents.map((_, index) => ({ kind: "incident" as const, index })),
    ...Object.keys(s.parameters).map((name) => ({ kind: "parameter" as const, name })),
  ];
}
