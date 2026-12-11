import { clock, dateText, diffPP, largeNumber, percent, timeDiff, timeMap, timeTable } from "./format";

test.each([
  ["percent", () => percent(0.714, "en"), "71.4%"],
  ["percent bg", () => percent(0.714, "bg"), "71,4 %"],
  ["large", () => largeNumber(12500, "en"), "12,500"],
  ["large bg", () => largeNumber(12500, "bg"), "12 500"],
  ["diff", () => diffPP(0.021, "en"), "+2.1 pp"],
  ["diff bg", () => diffPP(0.021, "bg"), "+2,1 п.п."],
  ["table time", () => timeTable(460, "en"), "7:40 min"],
  ["table time bg", () => timeTable(460, "bg"), "7:40 мин"],
  ["map time", () => timeMap(460, "en"), "7 min"],
  ["map time bg", () => timeMap(460, "bg"), "7 мин"],
  ["date", () => dateText(2026, 12, 15, "en"), "Tue 15 Dec 2026"],
  ["date bg", () => dateText(2026, 12, 15, "bg"), "вт, 15.12.2026"],
])("rule 15 %s", (_name, f, want) => {
  expect(f()).toBe(want);
});

test("negatives use a minus sign; 24-hour clock", () => {
  expect(diffPP(-0.005, "en")).toBe("\u22120.5 pp");
  expect(largeNumber(-1105, "en")).toBe("\u22121,105");
  expect(timeDiff(-18)).toBe("\u22120:18");
  expect(clock(17, 5)).toBe("17:05");
});
