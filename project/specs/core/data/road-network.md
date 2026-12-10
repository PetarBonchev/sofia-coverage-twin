# core/data/road-network — Road segments and nodes

## Dependencies
- none

## Input
- OpenStreetMap road network of Sofia Municipality (drivable roads).

## Output
- **Segments**: one row per direction of travel.
  - `id`, `from_node`, `to_node`
  - `length_m` (metres)
  - `road_type` (OSM `highway` value)
  - `speed_limit_kmh` (km/h, empty if OSM has none)
  - `contraflow` (true if this direction goes against a one-way street)
  - `geometry` (line, EPSG:4326)
- **Nodes**: `id`, `node_type`, `geometry` (point, EPSG:4326).

## Rules
1. A segment runs from one intersection to the next.
2. A segment is also split where its properties change (speed limit, road type, one-way).
3. A two-way street gives two segments, one per direction.
4. A one-way street gives one normal segment and one segment in the opposite direction with `contraflow = true`.
5. `node_type` is one of: `traffic_signals`, `roundabout`, `crossing`, `intersection`, `none`.
   - `traffic_signals`: OSM `highway=traffic_signals`.
   - `roundabout`: node on a `junction=roundabout` way where another road joins.
   - `crossing`: OSM `highway=crossing` without signals.
   - `intersection`: three or more roads meet, none of the above.
   - `none`: anything else.

## Examples
- A one-way street of 200 m between two intersections → 2 segments: A→B (`contraflow=false`), B→A (`contraflow=true`), both `length_m=200`.

## Out of scope
- Live traffic data.
- Lanes, turn restrictions.

## Open questions
- none
