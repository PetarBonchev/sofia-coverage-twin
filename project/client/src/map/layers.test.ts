import type { Map as MapLibreMap } from "maplibre-gl";
import { whenReady } from "./MapContext";
import { paintStreets } from "./StreetColours";

function fakeMap() {
  const state = new Map<number, string>();
  let calls = 0;
  let source = {};
  const map = {
    getSource: () => source,
    setFeatureState: ({ id }: { id: number }, { colour }: { colour: string }) => { calls++; state.set(id, colour); },
    removeFeatureState: ({ id }: { id?: number }) => { calls++; if (id === undefined) state.clear(); else state.delete(id); },
  } as unknown as MapLibreMap;
  return { map, state, count: () => { const n = calls; calls = 0; return n; }, renew: () => { source = {}; state.clear(); } };
}

test("streets: only those whose colour changes are painted again", () => {
  const f = fakeMap();
  paintStreets(f.map, [[1, "a"], [2, "b"], [3, "c"]]);
  f.count();
  paintStreets(f.map, [[1, "a"], [2, "x"]]);
  expect(f.count()).toBe(2);                              // 2 changes, 3 goes
  expect([...f.state]).toEqual([[1, "a"], [2, "x"]]);
  paintStreets(f.map, []);
  expect(f.state.size).toBe(0);
  paintStreets(f.map, [[1, "a"]]);
  f.renew();                                              // a new source starts bare
  paintStreets(f.map, [[1, "a"]]);
  expect([...f.state]).toEqual([[1, "a"]]);
});

test("a cancelled wait for the style does not run", () => {
  const waiting: (() => void)[] = [];
  const map = { isStyleLoaded: () => false, once: (_: string, fn: () => void) => waiting.push(fn) } as unknown as MapLibreMap;
  const ran: string[] = [];
  const cancel = whenReady(map, () => ran.push("old"));
  cancel();
  whenReady(map, () => ran.push("new"));
  waiting.reverse().forEach((fn) => fn());
  expect(ran).toEqual(["new"]);
});
