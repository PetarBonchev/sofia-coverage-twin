// Station changes of a scenario (scenarios/data `stations`): add, move, remove, set crews.
// The list is applied in order, as the server's apply_stations does; added stations get ids new1, new2, …
export type ServiceName = "ambulance" | "fire";
/** `origin: "recommend"` marks a change a recommendation made (recommend/view); the server ignores it. */
export type StationChange = (
  | { action: "add"; service: ServiceName; location: [number, number]; crews: number }
  | { action: "move"; id: string; location: [number, number] }
  | { action: "remove"; id: string }
  | { action: "set_crews"; id: string; crews: number; busy: number }) & { origin?: "recommend" };

export type BaseStation = { id: string; service: ServiceName; name: string; location: [number, number]; crews_total: number };
export type Station = { id: string; service: ServiceName; name: string | null; location: [number, number];
  crews: number; busy: number; added: boolean; moved: boolean; crewsChanged: boolean };

export const MAX_CREWS = 50;                  // core/data/stations, as the server's MAX_CREWS
const NEW = /^new(\d+)$/;

export function effectiveStations(base: BaseStation[], changes: StationChange[]): Station[] {
  const out = new Map<string, Station>(base.map((b) => [b.id, { id: b.id, service: b.service, name: b.name,
    location: b.location, crews: b.crews_total, busy: 0, added: false, moved: false, crewsChanged: false }]));
  let n = 0;
  for (const c of changes) {
    if (c.action === "add") {
      const id = `new${++n}`;
      out.set(id, { id, service: c.service, name: null, location: c.location, crews: c.crews, busy: 0,
        added: true, moved: false, crewsChanged: false });
      continue;
    }
    const s = out.get(c.id);
    if (!s) continue;
    if (c.action === "remove") out.delete(c.id);
    else if (c.action === "move") out.set(c.id, { ...s, location: c.location, moved: !s.added });
    else out.set(c.id, { ...s, crews: c.crews, busy: c.busy, crewsChanged: true });
  }
  return [...out.values()];
}

const round = ([lon, lat]: [number, number]): [number, number] => [Math.round(lon * 1e6) / 1e6, Math.round(lat * 1e6) / 1e6];
const addIndex = (changes: StationChange[], id: string): number => {
  const m = id.match(NEW);
  if (!m) return -1;
  let n = 0;
  return changes.findIndex((c) => c.action === "add" && ++n === Number(m[1]));
};

export function addStation(changes: StationChange[], service: ServiceName, location: [number, number], crews = 1): StationChange[] {
  return [...changes, { action: "add", service, location: round(location), crews }];
}

/** The id the station added last gets. */
export const lastAddedId = (changes: StationChange[]) => `new${changes.filter((c) => c.action === "add").length}`;

/** Moving an added station moves its add; moving a station twice keeps one move. */
export function moveStation(changes: StationChange[], id: string, location: [number, number]): StationChange[] {
  const loc = round(location);
  const i = addIndex(changes, id);
  if (i >= 0) return changes.map((c, j) => (j === i ? { ...c, location: loc } as StationChange : c));
  const j = changes.findIndex((c) => c.action === "move" && c.id === id);
  if (j >= 0) return changes.map((c, k) => (k === j ? { action: "move", id, location: loc } : c));
  return [...changes, { action: "move", id, location: loc }];
}

/** One set-crews change per station; back to the base crews with none busy drops it. */
export function setCrews(changes: StationChange[], base: BaseStation[], id: string, crews: number, busy: number): StationChange[] {
  const c = Math.max(0, Math.min(MAX_CREWS, Math.round(crews)));
  const b = Math.max(0, Math.min(c, Math.round(busy)));
  const i = addIndex(changes, id);
  if (i >= 0 && b === 0) {
    const rest = changes.filter((x) => !(x.action === "set_crews" && x.id === id));
    return rest.map((x) => (x === changes[i] ? { ...x, crews: c } as StationChange : x));
  }
  const orig = base.find((s) => s.id === id);
  const rest = changes.filter((x) => !(x.action === "set_crews" && x.id === id));
  if (orig && c === orig.crews_total && b === 0) return rest;
  const at = changes.findIndex((x) => x.action === "set_crews" && x.id === id);
  const change: StationChange = { action: "set_crews", id, crews: c, busy: b };
  if (at < 0) return [...rest, change];
  const out = [...changes];
  out[at] = change;
  return out;
}

/** Removing an added station takes back its add and every change to it; later new ids move down by one. */
export function removeStation(changes: StationChange[], id: string): StationChange[] {
  const i = addIndex(changes, id);
  if (i >= 0) {
    const k = Number(id.match(NEW)![1]);
    const renum = (x: string) => {
      const m = x.match(NEW);
      return m && Number(m[1]) > k ? `new${Number(m[1]) - 1}` : x;
    };
    return changes
      .filter((c, j) => j !== i && !("id" in c && c.id === id))
      .map((c) => ("id" in c ? { ...c, id: renum(c.id) } : c));
  }
  return [...changes.filter((c) => !("id" in c && c.id === id)), { action: "remove", id }];
}

/** Takes back what a recommendation put in: its added stations with every change to them (later new ids
 * move down, as for any removed add) and its moves. The user's own changes stay. */
export function withoutRecommended(changes: StationChange[]): StationChange[] {
  let out = changes;
  for (;;) {
    const i = out.findIndex((c) => c.action === "add" && c.origin === "recommend");
    if (i < 0) break;
    out = removeStation(out, `new${out.slice(0, i + 1).filter((c) => c.action === "add").length}`);
  }
  return out.filter((c) => c.origin !== "recommend");
}
