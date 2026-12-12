---
id: Q7
status: answered
blocks:
asked: 2026-12-12
answer: go with recommended. the intend is to present different choices that serve different purposes, so the final set should be unique 
---
future-district/data rule 2 wants one preset per type, but on the real Sofia data (version 2026-12-11) the rule 3 criteria find a square for only **6 of the 12 types**: `house_street`, `village_core`, `industrial_zone`, `mixed_centre`, `single_block`, `park`. Missing: `block_district`, `block_quarter`, `new_complex`, `house_district`, `business_park`, `road_grid`.

Cause: OSM tagging. Of 133,377 buildings, 92,234 (69%) are `building=yes` and only 15% have `building:levels`. So:
- **Height**: missing levels take the type default (`yes` → 1–2), so the median height of almost every square is ≤ 2 levels; no square reaches the ≥ 8 the panel-block types need.
- **Floor-area shares**: only 231 of 1,341 1 km squares have ≥ 50% tagged floor area, and Sofia's panel estates are mostly `yes`, so they fail. The spec's other choice (treat `yes` as residential inside residential land use) needs OSM land use, which is not loaded yet.

Measured (types found of 12):

| Option | Found |
|---|---|
| Spec as written (built now) | 6 |
| A: median height over buildings that have `building:levels` (≥ 3 in the square), defaults only if none | 7 (+ `block_quarter`) |
| A + drop the "≥ 50% tagged" rule (shares over tagged buildings only) | 8 (+ `house_district`) |

Still missing with A + that change: `block_district`, `new_complex`, `business_park`, `road_grid`.

Options:
1. A, plus load OSM `landuse=residential` and treat `yes` as residential inside it (the spec's own alternative), plus a fallback: if no square meets every criterion, take the square that meets the most (ties by rule 3.3), and mark that preset "approximate".
2. A + the fallback only (no land use).
3. Keep the criteria; the app offers only the types that were found.

Recommendation: 1. It keeps the spec's intent, adds the data the spec already names, and the fallback makes rule 2 hold on any data. The code changes are in `sct/data/presets.py` (`stats`, `match`, `build_all`) and candidate-sites reading for land use.

The code follows the spec as written; a type with no preset is refused in a scenario with `preset_not_available`.
