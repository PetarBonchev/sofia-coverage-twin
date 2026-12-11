# Glossary

One line per term used across the specs. The spec in brackets holds the full rule.

## Services and crews
- **Service**: ambulance or fire. The two are always routed and scored separately.
- **Station**: a place crews start from, of one service (core/data/stations).
- **Crew**: one vehicle with its team; the unit an incident asks for.
- **Free crew / busy crew**: a crew that can be sent / one already sent to an incident in the scenario. Only stations with a free crew are start points (core/logic/routing).
- **Incident**: a location and the number of crews it needs from each service (scenarios/data).
- **Dispatch**: choosing which stations send crews to an incident (core/logic/dispatch).

## Roads and time
- **Node**: a point of the road network where segments meet, with a node type (core/data/road-network).
- **Segment**: a directed piece of road between two nodes, split where its properties change.
- **Contraflow segment**: the reverse of a one-way segment, which emergency vehicles may use more slowly (core/logic/travel-time/segment-time).
- **Travel time**: time to drive a segment under the scenario conditions, plus the node delay (core/logic/travel-time/segment-time).
- **Snapping**: moving any point (building, station, map point) to the nearest point on the nearest segment; the straight line to it is walked (core/logic/travel-time/snapping).
- **Turnout**: the time from the call until the crew drives off (core/logic/routing).
- **Routing**: finding the fastest time from the stations to every node (core/logic/routing).
- **Cutoff**: the longest time routing looks for (default 40 min). Slower is `over_cutoff`.
- **Unreachable**: no station can reach it, or it is more than `max_walk` from a road.
- **Works**: a closed (`full`) or narrowed (`partial`) street in a scenario (core/logic/travel-time/works).

## People and places
- **Residents**: people who live at a place (census-based).
- **People present**: people at a place at the scenario's hour, residents shifted between night and day (core/data/population).
- **Population point**: a 100 m point carrying residents and its day/night ratio.
- **District**: one of the 24 districts of Sofia Municipality (core/data/districts).
- **Day type**: `mon` … `sun` or `holiday`; **season**: `normal`, `summer` or `winter_holidays` (scenarios/data).

## Results
- **Limit**: the time a service should arrive within (ambulance 8 min, fire 10 min by default; the user can change it).
- **KPI**: a number that scores coverage; each service has one **headline KPI** (kpis/logic).
- **Reached**: a point with a time at or under the limit.
- **Baseline**: the KPIs of the current stations in a reference scenario; scenarios show their difference from it (kpis/logic).
- **Target**: a D2 goal (T1–T4) that is measured and reported (kpis/logic).
- **White spot**: a place reached by neither service within its limit (kpis/logic).

## Scenarios and changes
- **Scenario**: the full set of inputs for one calculation at one moment (scenarios/data).
- **Unchanged twin**: a copy of a scenario with the same time and weather and none of its changes; shows the effect of the changes alone (compare/logic).
- **Reference scenario**: a ready scenario for comparison (`empty_roads`, `now`, `rush_hour`, `snow`, or one the user marks).
- **Live twin**: the `now` scenario and the next 24 hours, recalculated every hour, with alerts (live/logic).
- **Preset**: a copy of a real area of Sofia that the user places as a future district (future-district/data).
- **Gate**: a point where a preset's roads leave its area, joined to the nearest road.
- **Ideal point**: a candidate location every 300 m along main roads, used by the optimiser (candidate-sites/data).
- **Real spot**: a place where a station could actually be built, near an ideal point (candidate-sites/data).

## Data and checking
- **Data version**: all stored data at the moment of one OSM sync (data-sync/data).
- **Sync**: refreshing a source on its schedule (data-sync/data).
- **Parameter**: a named value with a default that a scenario may override (scenarios/data).
- **Validation**: comparing our times with real trips (validation/logic).
- **Calibration**: tuning all travel-time parameters together to lower the validation error.
- **Fitting set / check set**: the part of the trips used to tune / the part used to judge the tuning.
