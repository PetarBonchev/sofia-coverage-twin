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
   Readings (P6-08): routes are a map view of their own ("Routes" in the View dropdown) showing both services; in it the Service dropdown gives way and the top-right box holds the "All stations" switch and the legend of the two route colours, plus a line when crews are missing. The dispatch job returns each route also as a line. A route's label sits 40% along it for ambulance and 60% for fire, so routes sharing streets stay readable; times use the map format (`7 min`). Incidents are placed like stations: the Incident action takes the crews needed per service, then a map click; a placed incident is chosen and can change its crews, move or go. `MAX_NEED` (starting value 20 crews per service: well above what any station has) caps the crews one incident asks for. In every view other than Streets the streets are drawn neutral.

## Examples
- A sends 2 fire crews (240 s), B sends 1 (400 s) → two highlighted routes A → incident and B → incident. With "all stations" on, station C (520 s) is shown faded.

## Out of scope
- The colour values (core/view/style).

## Open questions
- none
