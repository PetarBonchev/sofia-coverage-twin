import { mix, steps } from "./color";
import { applyTokens, colors, fonts, map, populationSteps, themes } from "./tokens";

test("colours match core/view/style rule 7", () => {
  expect(colors).toEqual({
    background: "#F5F8FB", surface: "#FFFFFF", border: "#D8E1EA", muted: "#506176", text: "#172B42",
    accent: "#234EA0", accentLight: "#DFEBFF", ok: "#176344", warning: "#875400", error: "#A42034",
    mapBoxBorder: "#B7C7D7",
  });
});

test("fonts: Inter for text, JetBrains Mono for ids (rule 6)", () => {
  expect(fonts.sans.startsWith('"Inter"')).toBe(true);
  expect(fonts.mono.startsWith('"JetBrains Mono"')).toBe(true);
});

test("map colours match rule 8", () => {
  expect(map.routes).toEqual({ ambulance: "#234EA0", fire: "#AE350A" });
  expect(map.compareStops).toEqual(["#5E3C99", "#F2F2F2", "#E66101"]);
  expect(map.populationStops).toEqual(["#E9F5FB", "#7599DA", "#482779"]);
});

test("population: 10 steps, step k at k/9, ends exact, middle stop in between", () => {
  expect(populationSteps).toHaveLength(10);
  expect(populationSteps[0]).toBe("#E9F5FB");
  expect(populationSteps[9]).toBe("#482779");
  // k = 4.5 would be the blue stop; steps 4 and 5 sit either side of it
  expect(mix("#E9F5FB", "#7599DA", 8 / 9)).toBe(populationSteps[4]);
  expect(mix("#7599DA", "#482779", 1 / 9)).toBe(populationSteps[5]);
});

test("the mix is in linear sRGB, not gamma sRGB", () => {
  // black/white midpoint in linear light is #BCBCBC, not #808080
  expect(mix("#000000", "#FFFFFF", 0.5)).toBe("#BCBCBC");
  expect(steps(["#000000", "#FFFFFF"], 2)).toEqual(["#000000", "#FFFFFF"]);
});

test("applyTokens writes the CSS custom properties", () => {
  const el = document.createElement("div");
  applyTokens(el);
  expect(el.style.getPropertyValue("--color-accent")).toBe("#234EA0");
  expect(el.style.getPropertyValue("--font-mono")).toContain("JetBrains Mono");
});

test("foreground contrast and the time boundary survive red/green deficiencies", () => {
  const linear = (hex: string) => [1, 3, 5].map(i => {
    const v = parseInt(hex.slice(i, i + 2), 16) / 255;
    return v < .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4;
  });
  const dot = (a: number[], b: number[]) => a.reduce((s, v, i) => s + v * b[i], 0);
  for (const fg of [colors.text, colors.muted, colors.ok, colors.warning, colors.error, colors.accent,
    map.station.ambulance, map.station.fire]) {
    expect(1.05 / (.05 + dot(linear(fg), [.2126, .7152, .0722]))).toBeGreaterThanOrEqual(4.5);
  }
  // Full-severity Machado protanopia and deuteranopia, linear blue channel.
  for (const row of [[-.004, -.048, 1.052], [-.012, .043, .969]]) {
    expect(dot(linear(map.timeScale.under[1]), row) - dot(linear(map.timeScale.over[0]), row)).toBeGreaterThan(.4);
  }
});


test.each(Object.entries(themes))("%s has readable labels on all panel surfaces", (_, theme) => {
  function luminance(hex: string) {
    return [.2126, .7152, .0722].reduce((sum, weight, i) => {
      const v = parseInt(hex.slice(1 + i * 2, 3 + i * 2), 16) / 255;
      return sum + weight * (v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
    }, 0);
  }
  for (const bg of [theme.bg, theme.surface, theme.light]) {
    for (const fg of [theme.text, theme.muted, theme.accent, colors.error, colors.warning, colors.ok]) {
      expect((luminance(bg) + .05) / (luminance(fg) + .05), fg + " on " + bg).toBeGreaterThanOrEqual(4.5);
    }
  }
});
