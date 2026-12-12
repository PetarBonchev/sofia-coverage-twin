# core/data/buildings — Buildings

## Dependencies
- core/data/sources

## Input
- OpenStreetMap buildings in Sofia Municipality.

## Output
- One point per building, at its centre (EPSG:4326), with `building_type` (OSM `building` value) and `district`.

## Rules
1. Every OSM building is included, regardless of type.
2. Each building gets the district its centre falls in.
3. Buildings are snapped to streets like any other point (core/logic/travel-time/snapping).

Reading (P5-03): next to the centre point, each building keeps its footprint (`outline`) and the OSM `height` tag in metres (`height_m`). These are used only by the map (core/view/map rules 1–2); every computation still uses the point.

## Examples
- An OSM polygon with `building=apartments` → one point at its centre, `building_type = apartments`.

## Out of scope
- Number of people in a building (that is core/data/population).
- Fire risk per building type.

## Open questions
- none
