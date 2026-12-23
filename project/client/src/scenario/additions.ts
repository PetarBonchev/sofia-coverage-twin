// Future districts in a scenario (future-district/data): placed presets, single buildings, drawn roads.
export const PRESET_TYPES = ["block_district", "block_quarter", "new_complex", "house_district", "house_street", "village_core",
  "business_park", "industrial_zone", "mixed_centre", "single_block", "road_grid", "park"] as const;
export type PresetType = (typeof PRESET_TYPES)[number];

/** Rule 2: square sizes S 200 m, M 500 m, L 1 km. */
const L = 1000, M = 500, S = 200;
export const PRESET_SIZE_M: Record<PresetType, number> = {
  block_district: L, block_quarter: M, new_complex: M, house_district: L, house_street: S, village_core: M,
  business_park: L, industrial_zone: M, mixed_centre: M, single_block: S, road_grid: L, park: M,
};

export type PresetAddition = { kind: "preset"; type: PresetType; location: [number, number]; rotation: number };
export type Addition = PresetAddition | { kind: "building"; location: [number, number]; building_type: string; residents: number }
  | { kind: "road"; road_type: string; line: [number, number][] };
export type PresetInfo = { type: PresetType; residents: number; buildings: number; area_m2: number; approximate: boolean };

const round = ([lon, lat]: [number, number]): [number, number] => [Math.round(lon * 1e6) / 1e6, Math.round(lat * 1e6) / 1e6];
/** Rotation in whole degrees, 0–359. */
export const normalise = (deg: number) => ((Math.round(deg) % 360) + 360) % 360;

export function placePreset(list: Addition[], type: PresetType, at: [number, number], rotation: number): Addition[] {
  return [...list, { kind: "preset", type, location: round(at), rotation: normalise(rotation) }];
}
export function movePreset(list: Addition[], i: number, at: [number, number]): Addition[] {
  return list.map((a, j) => (j === i && a.kind === "preset" ? { ...a, location: round(at) } : a));
}
export function rotatePreset(list: Addition[], i: number, rotation: number): Addition[] {
  return list.map((a, j) => (j === i && a.kind === "preset" ? { ...a, rotation: normalise(rotation) } : a));
}
export function removeAddition(list: Addition[], i: number): Addition[] {
  return list.filter((_, j) => j !== i);
}

/** Whether a point lies in a placed preset's square. */
export function inSquare(p: [number, number], a: { type: PresetType; at: [number, number]; rotation: number }): boolean {
  const r = (a.rotation * Math.PI) / 180, cos = Math.cos(r), sin = Math.sin(r);
  const dx = (p[0] - a.at[0]) * 111_320 * Math.cos((a.at[1] * Math.PI) / 180), dy = (p[1] - a.at[1]) * 111_320;
  const h = PRESET_SIZE_M[a.type] / 2;
  return Math.abs(dx * cos - dy * sin) <= h && Math.abs(dx * sin + dy * cos) <= h;
}

/** Rule 7: the square of a placed preset, rotated clockwise about its centre (as the server places it). */
export function presetSquare(type: PresetType, at: [number, number], rotation: number): [number, number][] {
  return square(at, PRESET_SIZE_M[type], rotation);
}

export function square(at: [number, number], side: number, rotation: number): [number, number][] {
  const h = side / 2;
  const r = (rotation * Math.PI) / 180, cos = Math.cos(r), sin = Math.sin(r);
  const mPerLat = 111_320, mPerLon = 111_320 * Math.cos((at[1] * Math.PI) / 180);
  const corner = (x: number, y: number): [number, number] => {
    const dx = x * cos + y * sin, dy = -x * sin + y * cos;          // clockwise, as future-district rule 7 on the server
    return [at[0] + dx / mPerLon, at[1] + dy / mPerLat];
  };
  const ring = [corner(-h, h), corner(h, h), corner(h, -h), corner(-h, -h)];
  return [...ring, ring[0]];
}
