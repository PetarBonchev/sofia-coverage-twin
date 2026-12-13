# core/logic/dispatch — Sending crews to an incident

## Dependencies
- core/logic/routing
- core/logic/travel-time/snapping
- scenarios/data

## Input
- One incident: location, crews needed per service.
- Stations with their free crews (after earlier incidents in the list).
- Scenario conditions.

## Output
- Per service:
  - list of assigned crews: station id, number of crews, arrival time in seconds, route
  - `first_arrival_s`: arrival of the first crew
  - `full_arrival_s`: arrival of the last needed crew
  - `missing`: crews needed that no station could send
- Time and route from every reachable station, assigned or not (for display).
- Updated free crews per station.

## Rules
1. Each service is handled separately. Ambulances do not start from stations: they are dispatched in every snapshot of core/logic/ambulance-availability (rule 10); rules 2–7 below apply to fire and within each ambulance snapshot.
2. The time from every station to the incident is found under the scenario conditions (same travel time rules as routing, including `turnout_s`).
3. Stations are sorted by time, fastest first. Ties: more free crews first, then smaller id.
4. Crews are taken from the fastest station until its free crews run out, then from the next one, until the number needed is reached.
5. Assigned crews become busy. Coverage for the rest of the city is calculated with the updated free crews.
6. If all reachable free crews are not enough, the rest is reported as `missing`; `full_arrival_s` is empty.
7. Stations over the cutoff or unreachable are not used.

## Examples
- Need 3 fire crews. Station A: 2 free, 240 s. Station B: 1 free, 400 s. → A sends 2, B sends 1; `first_arrival_s` 240, `full_arrival_s` 400. A and B now have 0 free crews.
- Need 2, only 1 free crew in the city → 1 assigned, `missing` 1.

## Out of scope
- Crews returning to their station.
- Choosing which incident is more urgent.

## Open questions
- none
