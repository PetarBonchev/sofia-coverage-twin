# core/logic/routing — Fastest time from stations to every point

## Dependencies
- core/logic/travel-time/segment-time
- core/logic/travel-time/snapping
- core/data/stations

## Input
- Stations of one service (ambulance or fire), each with its number of free crews.
- Scenario conditions (passed on to segment-time).

## Output
- For each node of the road network: fastest time in seconds and the id of the station it comes from, or `over_cutoff`, or `unreachable`.
- The time at any point (building, map point) is derived from the node times by snapping.

## Rules
1. The two services are routed separately.
2. Only stations with at least one free crew are start points.
3. Time is from the station to the point.
4. The time must be the exact fastest route under the scenario conditions.
5. If the fastest time is above `cutoff` (parameter, default 40 min), the result is `over_cutoff`.
6. If no start point can reach the node, the result is `unreachable`.
7. If two stations give the same time, take the one with more free crews. If that is equal too, take the smaller id.

## Examples
- Station A reaches a node in 300 s, station B in 420 s → 300 s, station A.
- Station A has 0 free crews → A is ignored → 420 s, station B.
- Fastest time 50 min → `over_cutoff`.

## Out of scope
- Trips to hospitals and back.
- Crews moving over time.

## Open questions
- Target calculation time for a whole scenario. Set after the first version is measured.
