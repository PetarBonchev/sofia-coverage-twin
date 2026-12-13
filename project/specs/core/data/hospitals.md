# core/data/hospitals — Hospitals that receive ambulances

## Dependencies
- core/data/sources
- data-sync/data

## Input
- Transports per hospital, ЦСМП София 2023 (research/ambulance-model.md, Hospitals).
- A list kept in the repo of Sofia hospitals known to receive ambulance patients (news reports, hospital sites), each with name, location, whether it has an emergency department, and a source.
- OpenStreetMap hospitals inside Sofia Municipality, to check locations.

## Output
- One record per hospital: `id`, `name`, `location` (EPSG:4326), `emergency` (bool), `share` (optional).

## Rules
1. The repo list decides which hospitals receive ambulances. The big state hospitals with emergency departments are in it first; smaller ones are added when a source shows an ambulance took a patient there.
2. `share` is the hospital's part of ambulance transports, from the 2023 counts (St Anna 0.214, Pirogov 0.170, ISUL 0.078, VMA 0.073, Alexandrovska 0.066, Sofiamed 0.022, Tokuda 0.021, …). The ≈ 35 % without counts is split over the named hospitals without a count, by distance (ambulance-availability rule 4). Hospitals with no ambulance patients in 2023 (e.g. St Ivan Rilski) are not in the list.
3. Like stations, OSM differences are reported, never applied automatically.

## Out of scope
- Beds, departments, and hospitals refusing patients.
