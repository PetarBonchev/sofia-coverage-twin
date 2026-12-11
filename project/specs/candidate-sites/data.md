# candidate-sites/data — Where a station may go

## Dependencies
- core/data/road-network
- core/data/sources

## Input
- Road network.
- OpenStreetMap land use, parking areas and buildings.
- Existing stations and hospitals.
- User edits: added and removed spots.

## Output
- **Ideal points**: points along main roads where the optimiser may place a station.
- **Real spots**: places where a station can actually be built, each with `kind`, `area_m2`, location (centre, EPSG:4326).

## Rules
### Ideal points
1. Ideal points are placed every `ideal_spacing` (parameter, default 300 m) along roads of type `trunk`, `primary`, `secondary`, `tertiary`.
2. No ideal point lies inside a park, forest, water or protected area (OSM `leisure=park`, `landuse=forest`, `natural=water`, `natural=wood`, `boundary=protected_area`).

### Real spots
3. A real spot is one of:
   - `parking`: OSM `amenity=parking` with `parking=surface` or no `parking` tag.
   - `free_land`: OSM `landuse=brownfield`, `greenfield` or `construction`.
   - `building`: OSM `building=warehouse`, `industrial`, `garage`, `garages`, `retail`, `commercial`, `hangar` or `service`, with `building:levels` ≤ 2 or not set.
   - `station`: an existing station of either service.
   - `hospital`: a hospital.
   - `user`: a spot the user added.
4. A real spot must have `area_m2` ≥ the minimum for the service: `min_area_ambulance` (default 1000 m²), `min_area_fire` (default 2000 m²). `station`, `hospital` and `user` spots have no minimum.
5. Spots the user removed are excluded.

## Examples
- A 1,500 m² surface parking lot → real spot for ambulance, not for fire.

## Out of scope
- Ownership of the land.
- Whether a construction site is already being built on.

## Open questions
- none
