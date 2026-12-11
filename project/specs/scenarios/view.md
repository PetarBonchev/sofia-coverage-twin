# scenarios/view — Incident routes on the map

## Dependencies
- core/logic/dispatch
- core/view/style

## Input
- Dispatch result for each incident.

## Output
- Routes from stations to each incident on the map.

## Rules
1. Every station that sends crews has its route drawn, labelled with the number of crews and the arrival time.
2. The user can turn on the routes from all other reachable stations; they are drawn faded, labelled with their arrival time.
3. Routes use the route colours of their service (core/view/style), with a thin white edge.
4. The incident is drawn with the ring motif.

## Examples
- A sends 2 fire crews (240 s), B sends 1 (400 s) → two highlighted routes A → incident and B → incident. With "all stations" on, station C (520 s) is shown faded.

## Out of scope
- The colour values (core/view/style).

## Open questions
- none
