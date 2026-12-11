# recommend/logic — Recommended station locations

## Dependencies
- candidate-sites/data
- core/logic/routing
- kpis/logic
- scenarios/data

## Input
- Service: ambulance or fire.
- Mode:
  - `add`: add `k` new stations, each with `new_crews` crews (default 1).
  - `move`: move `k` existing stations; their crews move with them.
  - `redesign`: place all existing stations anew; their crews move with them.
- `k`: number of stations to add or move (default 2). Not used in `redesign`.
- A scenario (conditions under which coverage is calculated).

## Output
- For each recommended station:
  - the ideal point and the headline KPI gain if a station is placed there
  - up to `spot_count` (default 3) nearest real spots within `spot_radius` (default 1 km), each with its headline KPI gain and distance from the ideal point
  - in `move` mode: which existing station moves
- Headline KPI and `white_spot_people` before and after, using the ideal points and using the best real spots.
- Whether the solution is proven optimal.

## Rules
1. The optimiser places stations only on ideal points.
2. It maximises the service's headline KPI (kpis/logic) under the scenario.
3. The result must be optimal. If the optimiser stops at `time_limit` (parameter, default 60 s), it returns the best solution found and marks it as not proven optimal.
4. After the ideal points are chosen, each one is replaced in turn by each of its real spots (the other stations stay), and the headline KPI is recalculated. Real spots are sorted by that KPI, best first.
5. If an ideal point has no real spot within `spot_radius`, the output says so.
6. The other service is not changed and not considered.

## Examples
- `add`, ambulance, `k = 2` → two ideal points, e.g. "+18,000 people", with real spots "parking 400 m away: +16,500".

## Out of scope
- Cost of building or running a station.
- Choosing between services.

## Open questions
- none
