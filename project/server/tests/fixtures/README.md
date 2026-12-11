# Test fixtures (quality/fixtures)

Load them with `tests/fixture_data.py`. Tests never call the internet.

## `test_city/`: made-up town (rule 1)

`city.json` is built by `make_city.py`, which also writes `expected.json`. Change all three only together, in one commit (rule 5).

- 5 × 5 streets, 200 m apart, in UTM 34N (`EPSG:32634`). Every node, segment, point and polygon also has WGS84 `geometry`. Node `nRC` is row R (0 = north) and column C (0 = west).
- Row 2 and column 2 are `primary`; the rest are `residential`. Row 1 is one-way, westbound, so its eastbound segments are `contraflow`.
- `n11` and `n33` are `traffic_signals`, `n22` is a `roundabout`, corners are `none`, every other node is an `intersection`.
- Ambulance station `a1` sits on `n00` (north-west), fire station `f1` on `n44` (south-east), 2 crews each.
- Population points `p1`–`p8` are 20 m off the middle of one segment (snap at `f = 0.5`, 20 m walk). `p9` is 900 m south of the town, so it cannot be reached. Every point has a building with the same id number. `b10` is a shed 900 m from any road.
- Districts: `1 West` (x ≤ 400 m) and `2 East`. Their census counts equal the sum of their points.

### Scenarios in `expected.json`

| name | what |
|---|---|
| `empty_roads` | Monday 2026-12-14 08:00, `clear`, `city_congestion` all 0 |
| `rush_hour` | the same hour with the default TomTom table (`mon` 08:00 = 0.73) |
| `incident_then_coverage` | `empty_roads` plus one incident at `p4` that needs 1 ambulance crew and 3 fire crews, then coverage with the crews that are left |

Each scenario stores `segment_time_s`, `node_time_s` and `point_time_s` and `building_time_s` per service (turnout included), `kpis` for the city and each district, and the dispatch result for the incident. Readings the spec left open:

- `p90_time_s` is the smallest time at which the weighted share reached is ≥ 90% (no interpolation).
- A point exactly as far from two segments of one street piece takes the first in file order; it makes no difference, because snapping rule 4 tries both directions.

### Checked by hand (`empty_roads`)

- Residential: 30 km/h × 1.2 overspeed × traffic 1 = 36 km/h → 200 m in 20 s. Primary: 60 km/h → 12 s. Contraflow residential: 18 km/h → 40 s.
- `n00 → n01`: 20 s + 2 s intersection delay = 22 s; with 60 s turnout → **82 s**.
- `n00 → n04` along row 0: 4 × 20 s + 3 × 2 s (n01–n03) + 0 s (corner) = 86 s → **146 s**.
- `p1` beside `n00 → n01` at `f = 0.5`: 60 + 0.5 × 22 + 20 m / 1.25 m/s = 60 + 11 + 16 = **87 s**.
- Incident at `p4`: fire needs 3, `f1` has 2 → 2 sent, `missing` 1, `full_arrival_s` empty; fire coverage afterwards is `unreachable` everywhere.

## `real_sample/`: a cut of the real OSM extract (rule 3)

`oborishte.osm.pbf` is the Geofabrik Bulgaria extract of 2026-12-11 (md5 `8b0a545e109c5ab966107f2c38c008e1`), cut with `osmium extract -s complete_ways` to the boundary of Oborishte district (relation 3759437, saved as `oborishte_boundary.osm`).

## `recorded/`: API answers (rule 4)

- `open_meteo_forecast.json`: forecast for 7 days from 2026-12-11, Sofia centre, `elevation=550`, hourly `temperature_2m, precipitation, snow_depth, weather_code`, time zone Europe/Sofia. It has snow and fog hours.
- `open_meteo_archive.json`: archive for 2026-01-05 to 2026-01-18 with the same fields. It has snow.
- `routes_api_compute_routes.json`: **a stand-in**, not a recording. No Routes API key was available, so it is hand-made in the documented response shape and marked `"recorded": false`. See board question Q1.
