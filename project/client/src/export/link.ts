// export/logic rules 3-4: a link holds the scenario, the data version and the map view.
// The token is zlib-compressed JSON {v: 1, scenario, data_version, view} in URL-safe base64 (reading P3-05).
import type { ScenarioBody } from "../scenario/model";

export type LinkView = { center: [number, number]; zoom: number; bearing: number; pitch: number; layer: string; service: string };
export type LinkPayload = { v: 1; scenario: ScenarioBody; data_version: string; view: Partial<LinkView> };

export class LinkError extends Error {}

/** The token in `?link=…`, or null. */
export function linkToken(search: string): string | null {
  const t = new URLSearchParams(search).get("link");
  return t && t.length ? t : null;
}

function bytes(token: string): Uint8Array<ArrayBuffer> {
  const b64 = token.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - (token.length % 4)) % 4);
  const bin = atob(b64);
  const out = new Uint8Array(new ArrayBuffer(bin.length));
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

/** What a link holds; throws LinkError when it is not one of ours. */
export async function readLink(token: string): Promise<LinkPayload> {
  let text: string;
  try {
    const stream = new Blob([bytes(token)]).stream().pipeThrough(new DecompressionStream("deflate"));
    text = await new Response(stream).text();
  } catch {
    throw new LinkError("invalid_link");
  }
  let p: unknown;
  try { p = JSON.parse(text); } catch { throw new LinkError("invalid_link"); }
  const o = p as Partial<LinkPayload>;
  if (!o || o.v !== 1 || typeof o.scenario !== "object" || typeof o.data_version !== "string") throw new LinkError("invalid_link");
  return { v: 1, scenario: o.scenario as ScenarioBody, data_version: o.data_version, view: o.view ?? {} };
}

/** The map view as the link records it. */
export function viewOf(map: { getCenter(): { lng: number; lat: number }; getZoom(): number; getBearing(): number; getPitch(): number },
  layer: string, service: string): LinkView {
  const c = map.getCenter();
  const r = (n: number, d: number) => Math.round(n * 10 ** d) / 10 ** d;
  return { center: [r(c.lng, 6), r(c.lat, 6)], zoom: r(map.getZoom(), 2), bearing: r(map.getBearing(), 1), pitch: r(map.getPitch(), 1), layer, service };
}
