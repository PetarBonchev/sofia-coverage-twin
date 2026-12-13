import { mapNumbers } from "./ModelSettings";

test("numeric controls preserve nested keys, arrays and untouched values", () => {
  const values = { house: 2, other: [1, 2], levels: { apartments: 6 } };
  const changed = mapNumbers(values, (n, k) => k === "other.1" || k === "levels.apartments" ? n + 1 : n);
  expect(changed).toEqual({ house: 2, other: [1, 3], levels: { apartments: 7 } });
  expect(values.other).toEqual([1, 2]);
  expect(mapNumbers({ ambulance: 480, fire: 600 }, n => n / 60)).toEqual({ ambulance: 8, fire: 10 });
});
