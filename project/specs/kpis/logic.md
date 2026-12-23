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
| Ambulance | **reached_8** (headline) | % of people present reached within 8 min, each point weighted by the chance a free crew arrives in time (core/logic/ambulance-availability rule 9) |
| Ambulance | reached_15 | the same within 15 min |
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
   Output keys (P3-01): times are in seconds as `avg_time_s` and `p90_time_s`; each area also gives `people_present` and `residents`, and `headline` names the headline KPI of each service. A district with no people has no percentages or times (null).

## Baseline and targets
7. **Baseline**: the KPIs of the current stations in the four reference scenarios (compare/logic rule 5). Every scenario's KPIs are shown with their difference from a baseline the user picks (default `now`).
8. **Targets** from D2, measured and reported in the validation report (validation/logic), never a pass/fail gate for the build:

   | id | target | measured by |
   |---|---|---|
   | T1 | Recommendations cut `white_spot_people` by at least one fifth with at most 2 added or moved stations | recommend, `k = 2`, on each reference scenario; the achieved cut is reported as it is |
   | T2 | Travel times close to real car drives (D2 said Google Maps, within 20%, but its terms forbid keeping the times; current aim: median error around 15%) | validation/logic |
   | T3 | Every value can be traced to its source and fetch time | core/data/quality |

## Examples
- 3 points: 100 people at 5 min, 50 at 12 min, 10 unreachable → reached_8 = 100/160 = 62.5%; avg_time = (100×5 + 50×12 + 10×40) / 160 = 9.4 min.

## Out of scope
- A single combined score.
- Weighting by number of real calls.

## Open questions
- none
