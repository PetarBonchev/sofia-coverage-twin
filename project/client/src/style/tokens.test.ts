import { mix, steps } from "./color";
import { applyTokens, colors, fonts, map, populationSteps } from "./tokens";

test("colours match core/view/style rule 7", () => {
  expect(colors).toEqual({
    background: "#FAF9F7", surface: "#FFFFFF", border: "#E6E2DC", muted: "#6B655C", text: "#24211D",
    accent: "#4A55A2", accentLight: "#E3E5F4", ok: "#2F7A4F", warning: "#A86B0C", error: "#A8322D",
    mapBoxBorder: "#CFCAC1",
  });
});

test("fonts: Inter for text, JetBrains Mono for ids (rule 6)", () => {
  expect(fonts.sans.startsWith('"Inter"')).toBe(true);
  expect(fonts.mono.startsWith('"JetBrains Mono"')).toBe(true);
});

test("map colours match rule 8", () => {
  expect(map.routes).toEqual({ ambulance: "#4A55A2", fire: "#C4502A" });
  expect(map.compareStops).toEqual(["#5E3C99", "#F2F2F2", "#E66101"]);
  expect(map.populationStops).toEqual(["#FBEEDD", "#F0A060", "#8A4A1C"]);
});

test("population: 10 steps, step k at k/9, ends exact, middle stop in between", () => {
  expect(populationSteps).toHaveLength(10);
  expect(populationSteps[0]).toBe("#FBEEDD");
  expect(populationSteps[9]).toBe("#8A4A1C");
  // k = 4.5 would be the orange stop; steps 4 and 5 sit either side of it
  expect(mix("#FBEEDD", "#F0A060", 8 / 9)).toBe(populationSteps[4]);
  expect(mix("#F0A060", "#8A4A1C", 1 / 9)).toBe(populationSteps[5]);
});

test("the mix is in linear sRGB, not gamma sRGB", () => {
  // black/white midpoint in linear light is #BCBCBC, not #808080
  expect(mix("#000000", "#FFFFFF", 0.5)).toBe("#BCBCBC");
  expect(steps(["#000000", "#FFFFFF"], 2)).toEqual(["#000000", "#FFFFFF"]);
});

test("applyTokens writes the CSS custom properties", () => {
  const el = document.createElement("div");
  applyTokens(el);
  expect(el.style.getPropertyValue("--color-accent")).toBe("#4A55A2");
  expect(el.style.getPropertyValue("--font-mono")).toContain("JetBrains Mono");
});
