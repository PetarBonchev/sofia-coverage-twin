# core/data/population — Residents and people present

## Dependencies
- core/data/sources

## Input
- GHS-POP residents on a 100 m grid.
- NSI residents per district (census 2021).
- Sofiaplan district borders.
- ENACT-POP day and night population per month, 1 km grid.
- Scenario time: month, hour.

## Output
- **Population points**: one per 100 m GHS-POP cell with people, at the cell centre (EPSG:4326).
  - `residents`
  - `district`
- **People present** at each point for a given month and hour.

## Rules
1. Each population point gets the district its centre falls in.
2. Residents are scaled per district so the district total equals the NSI count: `residents = ghs_value × nsi_total / ghs_total_in_district`.
3. For each ENACT-POP 1 km cell and month: `day_ratio = day_population / night_population`.
4. Each population point takes the `day_ratio` of the 1 km cell it falls in.
5. People present = `residents × (night_share × 1 + day_share × day_ratio)`, where `day_share = hour_curve[hour]` (0 = night, 1 = day) and `night_share = 1 − day_share`.
6. `hour_curve` is a parameter (24 values, 0–1).
7. Population points are snapped to streets like any other point (core/logic/travel-time/snapping).

## Examples
- Point with 40 residents, `day_ratio` 0.5, hour 03:00 (`hour_curve` 0) → 40 present.
- Same point, hour 12:00 (`hour_curve` 1) → 20 present.

## Out of scope
- Individual people or trips.
- Tourists and commuters from outside the municipality beyond what ENACT-POP contains.

## Open questions
- Research `hour_curve` (starting idea: 0 at night, rising 07–09, 1 at 09–17, falling 17–19).
- Weekends: ENACT-POP has no weekday/weekend split. Use the night pattern for weekend days?
- Scenario time: traffic uses season, population uses month. Derive both from one scenario date?
