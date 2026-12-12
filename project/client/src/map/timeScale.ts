// core/view/time-scale: a colour is a share of the limit, never fixed minutes.

export const UNDER = ["#FCFDBF", "#FEA16E"] as const;   // rule 2: step 0 → 9
export const OVER = ["#969696", "#F2F2F2"] as const;    // rule 3: step 0 → 9, slower is lighter
export const WHITE = "#FFFFFF";                         // rule 4: white spot

// Defaults of the server parameters (sct/parameters.py): limit_s and cutoff.
export const DEFAULT_LIMIT_S = { ambulance: 480, fire: 600 } as const;
export const DEFAULT_CUTOFF_S = 2400;

const hex = (c: string) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));

/** Linear sRGB mix of two #RRGGBB colours at t in [0, 1]. */
export function mix(a: string, b: string, t: number): string {
  const [x, y] = [hex(a), hex(b)];
  return "#" + x.map((v, i) => Math.round(v + (y[i] - v) * t).toString(16).padStart(2, "0")).join("").toUpperCase();
}

/** Which part and step a time falls in; null time = over the cutoff or unreachable. */
export function stepOf(time: number | null | undefined, limit: number, max: number):
  { part: "under" | "over"; step: number } | { part: "white" } {
  if (time === null || time === undefined || !Number.isFinite(time) || time >= max) return { part: "white" };
  // steps are (i·w, (i+1)·w]; multiply first so 2.4 of 8 is exactly 3 and not 2.9999…
  const step = (x: number) => Math.min(9, Math.max(0, Math.ceil(x - 1e-9) - 1));
  if (time <= limit) return { part: "under", step: time <= 0 ? 0 : step((time * 10) / limit) };   // rule 5: 0 → step 0
  return { part: "over", step: step(((time - limit) * 10) / (max - limit)) };
}

export function colourFor(time: number | null | undefined, limit: number, max: number): string {
  const s = stepOf(time, limit, max);
  if (s.part === "white") return WHITE;
  const [a, b] = s.part === "under" ? UNDER : OVER;
  return mix(a, b, s.step / 9);
}

/** The 20 legend swatches (rule 6) with the minutes each step ends at. */
export function legend(limit: number, max: number): { colour: string; upTo: number; part: "under" | "over" }[] {
  const out: { colour: string; upTo: number; part: "under" | "over" }[] = [];
  for (let i = 0; i < 10; i++) out.push({ part: "under", colour: mix(UNDER[0], UNDER[1], i / 9), upTo: ((i + 1) * limit) / 10 });
  for (let j = 0; j < 10; j++) out.push({ part: "over", colour: mix(OVER[0], OVER[1], j / 9), upTo: limit + ((j + 1) * (max - limit)) / 10 });
  return out;
}

/** Limit and max of a service in seconds, from the scenario's parameters. */
export function limitsOf(parameters: Record<string, unknown>, service: "ambulance" | "fire"): { limit: number; max: number } {
  const ls = (parameters.limit_s ?? {}) as Record<string, number>;
  const cutoff = typeof parameters.cutoff === "number" ? parameters.cutoff : DEFAULT_CUTOFF_S;
  return { limit: ls[service] ?? DEFAULT_LIMIT_S[service], max: cutoff };
}
