// Incidents of a scenario (scenarios/data `incidents`): location and crews needed per service, in list order.
import type { Incident } from "./model";

export const MAX_NEED = 20;           // crews one incident can ask for (starting value: well above any station)

const round = ([lon, lat]: [number, number]): [number, number] => [Math.round(lon * 1e6) / 1e6, Math.round(lat * 1e6) / 1e6];
const need = (n: number) => Math.max(0, Math.min(MAX_NEED, Math.round(n)));

export function addIncident(list: Incident[], location: [number, number], ambulance: number, fire: number): Incident[] {
  return [...list, { location: round(location), ambulance: need(ambulance), fire: need(fire) }];
}
export function moveIncident(list: Incident[], i: number, location: [number, number]): Incident[] {
  return list.map((x, j) => (j === i ? { ...x, location: round(location) } : x));
}
export function setNeeds(list: Incident[], i: number, ambulance: number, fire: number): Incident[] {
  return list.map((x, j) => (j === i ? { ...x, ambulance: need(ambulance), fire: need(fire) } : x));
}
export function removeIncident(list: Incident[], i: number): Incident[] {
  return list.filter((_, j) => j !== i);
}
