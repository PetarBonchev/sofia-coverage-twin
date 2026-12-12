// @vitest-environment node
// export/logic rules 3-4 on the client: reading a link the server made, and the pinned data version.
import { describe, expect, it } from "vitest";
import { pinVersion, withPinned } from "../api/pin";
import { LinkError, linkToken, readLink, viewOf } from "./link";

/** As the server makes it: zlib, URL-safe base64 without padding. */
async function token(o: unknown): Promise<string> {
  const stream = new Blob([JSON.stringify(o)]).stream().pipeThrough(new CompressionStream("deflate"));
  const b = new Uint8Array(await new Response(stream).arrayBuffer());
  return btoa(String.fromCharCode(...b)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

describe("links", () => {
  it("rule 4: a link holds the scenario, the data version and the view", async () => {
    const payload = { v: 1, scenario: { time: "2026-12-14T08:00", weather: "snow" }, data_version: "2026-12-01",
      view: { center: [23.3, 42.7], zoom: 13, layer: "areas", service: "fire" } };
    const t = await token(payload);
    expect(linkToken(`?x=1&link=${t}`)).toBe(t);
    expect(await readLink(t)).toEqual(payload);
  });
  it("a token made as the server makes it (zlib level 9, no padding) is read", async () => {
    const fromServer = "eNpNi0EKgCAURO8y64KvRYTnaB9SH3KRH1QUEu-e7dq8xbx5FadNds8cohMPA016GZUeSWFAPNjb4ASmIrmbf17NG62GqL8K23Rx6DJ6KWgDMozqdFy-8hG5-zC19gL91yBF";
    expect(await readLink(fromServer)).toEqual({ v: 1, scenario: { time: "2026-12-14T08:00", weather: "snow" }, data_version: "2026-12-01", view: { zoom: 13 } });
  });
  it("a token that is not ours is refused", async () => {
    await expect(readLink("not-a-token")).rejects.toBeInstanceOf(LinkError);
    await expect(readLink(await token({ v: 2, scenario: {}, data_version: "x" }))).rejects.toBeInstanceOf(LinkError);
    expect(linkToken("?a=1")).toBeNull();
  });
  it("the view is rounded for the link", () => {
    const m = { getCenter: () => ({ lng: 23.31234567, lat: 42.6987654 }), getZoom: () => 12.3456, getBearing: () => 10.04, getPitch: () => 0 };
    expect(viewOf(m, "streets", "ambulance")).toEqual({ center: [23.312346, 42.698765], zoom: 12.35, bearing: 10, pitch: 0, layer: "streets", service: "ambulance" });
  });
  it("an opened link pins its data version for every job", () => {
    pinVersion("2026-12-01");
    expect(withPinned({ scenario: {} })).toEqual({ scenario: {}, data_version: "2026-12-01" });
    expect(withPinned({ data_version: "2026-12-11" })).toEqual({ data_version: "2026-12-11" });
    pinVersion(null);
    expect(withPinned({ scenario: {} })).toEqual({ scenario: {} });
  });
});
