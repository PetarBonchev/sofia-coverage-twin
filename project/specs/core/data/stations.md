# core/data/stations — Ambulance and fire stations

## Dependencies
- core/data/sources
- data-sync/data

## Input
- The station list kept in the repo, made from the services' public lists: for each station its service, name, address and location.
- OpenStreetMap: `emergency=ambulance_station` or `amenity=ambulance_station`, and `amenity=fire_station`, inside Sofia Municipality.

## Output
- One record per station: `id`, `service` (`ambulance` or `fire`), `name`, `location` (EPSG:4326), `crews_total`.
- A list of differences between the repo list and OSM.

## Rules
1. The repo list decides which stations exist and where they are. OSM is only used to check it.
2. `id` is fixed in the repo list and never reused, so scenarios keep pointing at the same station across syncs.
3. `crews_total` is 2 for every station by default. Where a real number is known, the repo list holds it. The user can change the base number in Settings, and a scenario can change it with "set crews" (scenarios/data).
4. At every OSM sync, a station of the same service within `match_radius` (parameter, default 300 m) counts as the same station. Stations found only in the list or only in OSM are reported as differences; nothing changes automatically.
5. With no changes in a scenario, every crew is free.
6. Ambulance crews on duty in a given hour are `ambulance_crews_on_duty` (starting value 30, owner's estimate; core/logic/ambulance-availability). They are split over the ambulance stations in the repo list's proportions, or equally where the list has no number; the station list is checked against the service's central base and substations.

## Examples
- The list has ambulance station 7 at Lyulin; OSM has an ambulance station 120 m away → same station, no difference.
- OSM has a new fire station that is not in the list → reported; the list is updated by hand if it is real.

## Out of scope
- Crews moving between stations during the day.
- Hospitals (candidate-sites/data).

## Open questions
- 
