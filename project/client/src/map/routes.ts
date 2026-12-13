// scenarios/view: which routes are drawn and how they are labelled.
import { map } from "../style/tokens";
import type { Service } from "./MapViewContext";

export type Route = { station: string; crews?: number; arrival_s?: number | null; time_s?: number | null;
  route: number[]; line: [number, number][] };
export type ServiceDispatch = { chance?: number; missing_chance?: number;
  perimeter?: [number, number][][]; positions?: { location: [number, number]; share: number; within: boolean }[];
  assigned: { station: string; crews: number; arrival_s: number; route: number[]; line: [number, number][] }[];
  first_arrival_s: number | null; full_arrival_s: number | null; missing: number;
  stations: { station: string; time_s: number | null; route: number[]; line: [number, number][]; free_crews: number }[] };
export type Dispatch = { incident: number; location: [number, number]; ambulance: ServiceDispatch; fire: ServiceDispatch };
export type DispatchResult = { dispatches: Dispatch[]; data_version: string };

export const ROUTE_COLOURS: Record<Service, string> = map.routes;   // core/view/style

export type DrawnRoute = { key: string; service: Service; station: string; line: [number, number][]; faded: boolean;
  crews: number | null; time_s: number };

/** Rule 1: every station that sends crews; rule 2: with `all` on, every other reachable station, faded. */
export function drawnRoutes(r: DispatchResult, all: boolean): DrawnRoute[] {
  const out: DrawnRoute[] = [];
  for (const d of r.dispatches) {
    for (const svc of ["ambulance", "fire"] as const) {
      const sd = d[svc];
      const sent = new Set(sd.assigned.map((a) => a.station));
      for (const a of sd.assigned) {
        if (a.line.length < 2) continue;
        out.push({ key: `${d.incident}-${svc}-${a.station}`, service: svc, station: a.station, line: a.line, faded: false,
          crews: a.crews, time_s: a.arrival_s });
      }
      if (!all) continue;
      for (const s of sd.stations) {
        if (sent.has(s.station) || s.time_s === null || s.line.length < 2) continue;      // dispatch rule 7: unreachable not drawn
        out.push({ key: `${d.incident}-${svc}-${s.station}-other`, service: svc, station: s.station, line: s.line, faded: true,
          crews: null, time_s: s.time_s });
      }
    }
  }
  // faded under the highlighted ones
  return out.sort((a, b) => Number(b.faded) - Number(a.faded));
}

/** Where a route's label sits along it: ambulance and fire labels apart, so routes that share streets stay readable. */
export const LABEL_AT: Record<Service, number> = { ambulance: 0.4, fire: 0.6 };

/** A point the share `at` along a line, by length (halfway by default). */
export function halfway(line: [number, number][], at = 0.5): [number, number] {
  const seg = line.slice(1).map((p, i) => Math.hypot(p[0] - line[i][0], (p[1] - line[i][1]) * 1.35));
  let left = seg.reduce((a, b) => a + b, 0) * at;
  for (let i = 0; i < seg.length; i++) {
    if (left <= seg[i]) {
      const t = seg[i] ? left / seg[i] : 0;
      return [line[i][0] + t * (line[i + 1][0] - line[i][0]), line[i][1] + t * (line[i + 1][1] - line[i][1])];
    }
    left -= seg[i];
  }
  return line[line.length - 1];
}
