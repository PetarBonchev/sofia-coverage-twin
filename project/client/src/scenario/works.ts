// Works on streets (scenarios/data `works`; core/logic/travel-time/works).
// Segments are directed: the two directions of a street are two segments with
// swapped end nodes. `direction: "one"` closes only the segment named.
import type { Works } from "./model";

export type Segment = { id: number; from: number; to: number; coords: [number, number][]; road_type?: string };
export type WorksState = Works["state"];

/** The works entry on a street, whichever of its two directions was named. */
export function worksIndex(works: Works[], seg: Segment, reverse: Segment | null): number {
  return works.findIndex((w) => w.segment === seg.id || (reverse !== null && w.segment === reverse.id));
}

export type WorksDraft = { state: WorksState; direction: "both" | "one" };

/** Clicking a street toggles it: a street with works is opened again, any other gets works as the draft says.
 * `index` is the new works, or null when the click removed them. */
export function toggleWorks(works: Works[], seg: Segment, reverse: Segment | null, draft: WorksDraft): { works: Works[]; index: number | null } {
  const i = worksIndex(works, seg, reverse);
  if (i >= 0) return { works: removeWorks(works, i), index: null };
  return { works: [...works, { segment: seg.id, state: draft.state, direction: draft.direction }], index: works.length };
}

export function setState(works: Works[], i: number, state: WorksState): Works[] {
  return works.map((w, j) => (j === i ? { ...w, state } : w));
}

/** Both directions, or only the direction of segment `id` (works rule 4). */
export function setDirection(works: Works[], i: number, direction: "both" | "one", id: number): Works[] {
  return works.map((w, j) => (j === i ? { ...w, direction, segment: id } : w));
}

export function removeWorks(works: Works[], i: number): Works[] {
  return works.filter((_, j) => j !== i);
}

const COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"] as const;
export type Compass = (typeof COMPASS)[number];

/** The compass heading from the segment's first point to its last. */
export function heading(coords: [number, number][]): Compass {
  const [a, b] = [coords[0], coords[coords.length - 1]];
  const lat = ((a[1] + b[1]) / 2) * (Math.PI / 180);
  const dx = (b[0] - a[0]) * Math.cos(lat), dy = b[1] - a[1];
  const deg = (Math.atan2(dx, dy) * 180 / Math.PI + 360) % 360;
  return COMPASS[Math.round(deg / 45) % 8];
}

export function midpoint(coords: [number, number][]): [number, number] {
  return coords[Math.floor(coords.length / 2)] ?? coords[0];
}
