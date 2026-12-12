// core/view/usability: every translation key has Bulgarian text, with the same {{params}}.
import bg from "./bg.json";
import en from "./en.json";

type Tree = { [k: string]: string | Tree };
const leaves = (o: Tree, p = ""): [string, string][] =>
  Object.entries(o).flatMap(([k, v]) => (typeof v === "string" ? [[p + k, v] as [string, string]] : leaves(v, `${p}${k}.`)));
const params = (s: string) => [...s.matchAll(/\{\{(\w+)\}\}/g)].map((m) => m[1]).sort();

test("Bulgarian has exactly the English keys", () => {
  expect(leaves(bg as Tree).map(([k]) => k).sort()).toEqual(leaves(en as Tree).map(([k]) => k).sort());
});

test("every Bulgarian text is filled and keeps the English params", () => {
  const b = new Map(leaves(bg as Tree));
  for (const [k, v] of leaves(en as Tree)) {
    expect(b.get(k)?.trim(), k).toBeTruthy();
    expect(params(b.get(k)!), k).toEqual(params(v));
  }
});
