# export/logic — Exporting results

## Dependencies
- scenarios/data
- kpis/logic
- compare/logic
- recommend/logic

## Input
- What is on screen: one scenario, a comparison of two, or a recommendation.
- The current map view (position, zoom, active layers).
- The current UI language.

## Output
- **PDF report**, **link**, or **CSV**.

## Rules
### PDF report (for presenting a decision)
1. Contains, in order:
   1. title and date of generation
   2. the scenario in plain words (every field that differs from its default)
   3. the map as on screen
   4. headline KPIs, then all KPIs, for the city
   5. KPIs per district (table)
   6. for a comparison: A, B and the difference in every table
   7. for a recommendation: each recommended station with its gain and real spots
   8. data sources with the time each was fetched
2. Language = the current UI language.

### Link (for sharing a scenario)
3. The link holds the scenario, the data version and the map view.
4. Opening it shows the same scenario with the same data version and the same view.

### CSV (for working with the numbers)
5. One row for the city and one per district; one column per KPI.
6. For a comparison: three columns per KPI (A, B, difference).
7. UTF-8 with BOM, so Excel shows Cyrillic correctly. Headers in the current UI language.

## Examples
- A comparison exported as CSV → columns `district, reached_8_A, reached_8_B, reached_8_diff, …`.

## Out of scope
- GIS formats: the data is available through the OGC API.

## Open questions
- none
