# core/logic/travel-time/time-of-day — Slowdown by day and hour

## Dependencies
- core/data/road-network

## Input
- Day type: `mon`, `tue`, `wed`, `thu`, `fri`, `sat`, `sun`, `holiday`.
- Hour (0–23).
- Season: `normal`, `summer`, `winter_holidays`.
- Segment `road_type`.

## Output
- `time_of_day` factor, between 0 and 1.0 (1.0 = empty roads).

## Rules
1. `time_of_day = 1 / (1 + city_congestion[day][hour] × season_factor[season] × road_weight[road_type])`.
2. `city_congestion[day][hour]`: 7 × 24 table for the whole city, as extra travel time over free flow (0.5 = 50% slower). Source: TomTom Traffic Index for Sofia (congestion by day of week and hour).
3. `holiday` uses the `sun` row.
4. `season_factor`: multiplier on congestion. `normal` = 1.0.
5. `road_weight[road_type]`: how strongly a road type feels the city congestion (big roads more, small streets less).
6. All tables are parameters.

## Examples
- city_congestion 0.5, season `normal`, road_weight 1.0 → 1 / 1.5 = 0.67.
- `holiday`, 08:00 → uses `city_congestion[sun][8]`.

## Out of scope
- Per-street traffic data.
- A calendar of holidays (the scenario has a `holiday` flag, see scenarios/data).

## Open questions
- Research `city_congestion` (7 × 24).
- Research `season_factor` for `summer` and `winter_holidays`, and their date ranges.
- Research `road_weight` per road type.
