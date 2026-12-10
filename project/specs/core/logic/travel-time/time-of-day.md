# core/logic/travel-time/time-of-day — Slowdown by hour

## Dependencies
- core/data/road-network

## Input
- Hour (0–23), segment `road_type`.

## Output
- `time_of_day` factor, between 0 and 1.0 (1.0 = empty roads).

## Rules
1. `time_of_day = 1 / (1 + city_congestion[hour] × road_weight[road_type])`.
2. `city_congestion[hour]`: one hourly curve for the whole city, as extra travel time over free flow (0.5 = 50% slower). Source: TomTom Traffic Index for Sofia.
3. `road_weight[road_type]`: how strongly a road type feels the city congestion (big roads more, small streets less).
4. Both tables are parameters.

## Examples
- city_congestion 0.5, road_weight 1.0 → 1 / 1.5 = 0.67.

## Out of scope
- Per-street traffic data.

## Open questions
- Research `city_congestion` per hour.
- Research `road_weight` per road type.
- Do weekdays and weekends differ?
