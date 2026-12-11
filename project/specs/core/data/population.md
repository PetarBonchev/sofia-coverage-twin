# core/data/population — Residents and people present

## Dependencies
- core/data/sources
- core/data/districts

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
3. For each ENACT-POP 1 km cell and month: `day_ratio = day_population / residents_in_cell`, where `residents_in_cell` is the sum of the scaled residents (rule 2) of the population points in that cell. ENACT-POP's own night count is not used: it is from 2011 and does not match GHS-POP's residents, which made ratios of up to 2,546 (Q5). A cell with no residents, and a point outside every ENACT-POP cell, keep `day_ratio = 1`.
4. Each population point takes the `day_ratio` of the 1 km cell it falls in.
5. People present = `residents × (night_share × 1 + day_share × day_ratio)`, where `day_share = hour_curve[hour]` (0 = night, 1 = day) and `night_share = 1 − day_share`.
6. `hour_curve` is a parameter (24 values, 0–1); default (project/research/parameters.md §7):

   | hour | 00–06 | 07 | 08 | 09 | 10–15 | 16 | 17 | 18 | 19 | 20 | 21–23 |
   |---|---|---|---|---|---|---|---|---|---|---|---|
   | `hour_curve` | 0 | 0.25 | 0.6 | 0.9 | 1.0 | 0.9 | 0.6 | 0.3 | 0.15 | 0.05 | 0 |
7. On Saturdays, Sundays and holidays `day_share` is 0 at every hour (the night pattern: people mostly at home).
8. Population points are snapped to streets like any other point (core/logic/travel-time/snapping).

## Examples
- Point with 40 residents, `day_ratio` 0.5, hour 03:00 (`hour_curve` 0) → 40 present.
- Same point, hour 12:00 (`hour_curve` 1) → 20 present.
- Same point, Sunday 12:00 → 40 present.

## Out of scope
- Individual people or trips.
- Tourists and commuters from outside the municipality beyond what ENACT-POP contains.

## Open questions
