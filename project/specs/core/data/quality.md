# core/data/quality — Checks on every data load

## Dependencies
- core/data/sources
- data-sync/data

## Input
- A newly loaded data set (any source), and the previous data version.

## Output
- A quality report per load: each check with pass, warning or fail, and the numbers behind it.

## Rules
1. Every load runs the checks of its source before it becomes part of a data version.
2. A **fail** stops the load: the last good data stays (data-sync/data rule 6). A **warning** keeps the load and shows in the Data sources screen.
3. Checks:

   | source | check | fail | warning |
   |---|---|---|---|
   | all | geometry valid and inside Sofia Municipality (with a 1 km margin) | any invalid, or more than 1% of features outside the margin | — |
   | all | every value has source and fetch time | any missing | — |
   | roads | road length compared with the previous version | change > 10% | change > 2% |
   | roads | share of nodes in the largest connected part of the network | < 95% | < 99% |
   | buildings | count compared with the previous version | change > 10% | change > 2% |
   | population | residents per district equal the NSI total | difference > 1 person | — |
   | districts | exactly 24 districts, each with a census count | otherwise | — |
   | stations | every repo station matched in OSM (core/data/stations rule 4) | — | any unmatched |
   | weather | hours in the stored forecast | < 24 | < 7 × 24 |

   Features outside the margin fail only above a share, with no warning below it: the extract keeps whole every way that crosses the border, so some road segments always reach past the margin (December 2026: 16 of 171,860 segments, up to 7.3 km out). A broken cut or a wrong border puts far more outside.

4. All thresholds are parameters.
5. The quality reports of the data version in use are part of the PDF export's sources section (export/logic).

## Examples
- A weekly OSM extract has 30% fewer roads (a broken download) → fail; last week's roads stay.
- 2 fire stations not found in OSM → warning, listed by name.

## Out of scope
- Fixing data by hand inside the app.

## Open questions
- 
