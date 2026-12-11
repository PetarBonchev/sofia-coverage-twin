---
id: Q5
status: answered 
blocks: P1-05
asked: 2026-12-11
answer: go with recommended 
---
core/data/population rules 3–5 give each point `residents × day_ratio` with `day_ratio = ENACT day ÷ ENACT night` of its 1 km cell. On the real Sofia data this blows up: the people present at Tuesday 12:00 add up to **16.6 million** (residents 1,274,290; ENACT daytime total in the area 1.81 million).

Cause: GHS-POP (2020) puts residents in cells where ENACT-POP (2011) has almost nobody at night, e.g. the cell at 23.32, 42.74 (Nadezhda/Илиянци industrial area): ENACT night ≈ 1, day ≈ 2,546, so `day_ratio` = 2,546 and 1,000 GHS residents there become 2.5 million people. 4,022 points (67,160 residents) have a ratio above 5. Also, 509 ENACT cells have no night population at all, so rule 3 gives no ratio; the code keeps the residents (ratio 1) there.

Totals at Tuesday 12:00 (December) for the options:

| Option | People present |
|---|---|
| Spec as written | 16,646,125 |
| Cap `day_ratio` at 3 / 5 / 10 | 1,640,239 / 1,804,768 / 2,102,037 |
| Use the ratio only where ENACT night ≥ 100, else 1 | 2,133,683 |
| `day_ratio = ENACT day ÷ GHS residents in the cell` (scaled) | 1,623,218 |

Recommendation: the last option. It keeps the spec's formula (rule 5) but measures the day population against the residents the app actually uses, so a cell's daytime people equal ENACT's day count there; the city total stays close to ENACT (1.62 M). Cells with no GHS residents keep ratio 1. If a simpler rule is preferred: a cap parameter `max_day_ratio` (5 gives 1.80 M).

The code follows the spec as written; switching to any option is a few lines in `sct/data/population.py` (`day_ratio`, `ratios_at`).
