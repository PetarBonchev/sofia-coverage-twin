# core/logic/travel-time/segment-time — Travel time of one segment

## Dependencies
- core/data/road-network
- core/logic/travel-time/base-speed
- core/logic/travel-time/time-of-day
- core/logic/travel-time/weather
- core/logic/travel-time/works
- core/logic/travel-time/intersections

## Input
- One segment.
- Scenario conditions: hour (0–23), weather condition, works on the segment.
- Vehicle mode: `emergency` (default) or `car` (used only by validation/logic).
- Parameters: `overspeed` (default 1.2), `emergency_bonus` (default 1.7), `contraflow_factor` (default 0.5). Values: project/research/parameters.md (§6), starting points for calibration (validation/logic).

## Output
- Travel time of the segment in seconds, or "closed".

## Rules
1. `speed = base_speed × overspeed × traffic × weather × works × direction` (km/h).
2. `base_speed` comes from base-speed.
3. `overspeed`: emergency vehicles may exceed the speed limit. Multiplier on the base speed, default 1.2.
4. `traffic = min(1.0, time_of_day × emergency_bonus)`.
   - `time_of_day` comes from time-of-day (≤ 1.0, slowdown from other drivers).
   - `emergency_bonus`: how much faster an emergency vehicle with sirens moves than normal traffic on the same segment at the same hour, because other drivers make way. 1.0 = no bonus. It only cancels congestion, so `traffic` never exceeds 1.0. Used for calibration; the value used is reported.
5. `weather` comes from weather.
6. `works` comes from works. If the segment is fully closed, the result is "closed".
7. `direction = contraflow_factor` if the segment has `contraflow = true`, else 1.0.
8. `time_s = length_m / (speed × 1000 / 3600) + node_delay_s`, where `node_delay_s` is the delay of the segment's end node from intersections.
9. All factors are parameters that can be changed without changing code.
10. In `car` mode, `overspeed` = 1, `emergency_bonus` = 1, contraflow segments are not used, and node delays are the `car` delays from intersections.

## Examples
- 500 m, base 50 km/h, overspeed 1.2, time_of_day 0.5, bonus 1.0, clear weather, no works, normal direction → speed 30 km/h → 60 s + node delay.
- Same, but bonus 1.5 → traffic 0.75 → speed 45 km/h → 40 s + node delay.
- Same, but bonus 3.0 → traffic capped at 1.0 → speed 60 km/h → 30 s + node delay.

## Out of scope
- Routing between segments (core/logic/routing).

## Open questions
- none
