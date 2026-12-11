# kpis/logic — Key performance indicators

## Dependencies
- core/logic/routing
- core/logic/travel-time/snapping
- core/data/population
- core/data/buildings
- core/data/districts

## Input
- Routing result per service for a scenario (first crew arrival time at every point).
- Population points with people present and residents for the scenario time.
- Buildings.
- Time limits (parameters): ambulance 8 and 15 min, fire 10 min.

## Output
- The KPIs below, for the whole city and for each district.

| Service | KPI | Definition |
|---|---|---|
| Ambulance | **reached_8** (headline) | % of people present at points with time ≤ 8 min |
| Ambulance | reached_15 | % of people present at points with time ≤ 15 min |
| Ambulance | avg_time | average time, weighted by people present |
| Ambulance | p90_time | time within which 90% of people present are reached |
| Fire | **reached_10** (headline) | % of residents at points with time ≤ 10 min |
| Fire | buildings_10 | % of buildings with time ≤ 10 min |
| Fire | avg_time | average time, weighted by residents |
| Fire | p90_time | time within which 90% of residents are reached |
| Both | white_spot_people | people present at points where ambulance > 8 min and fire > 10 min |

## Rules
1. The time of a point is the arrival time of the first crew of that service.
2. `over_cutoff` and `unreachable` points count as not reached, and as `cutoff` (40 min) in averages and percentiles.
3. Each service has one headline KPI (bold). Configurations are compared by the headline KPI first; the others are shown as detail.
4. Services are never combined into one score.
5. Time limits can be changed by the user; KPI names follow the limit in use.
6. Percentages are rounded to 0.1, times to whole seconds, in the output only.

## Examples
- 3 points: 100 people at 5 min, 50 at 12 min, 10 unreachable → reached_8 = 100/160 = 62.5%; avg_time = (100×5 + 50×12 + 10×40) / 160 = 9.4 min.

## Out of scope
- A single combined score.
- Weighting by number of real calls.

## Open questions
- none
