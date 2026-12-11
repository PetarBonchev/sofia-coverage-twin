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
6. All tables are parameters. Values: project/research/parameters.md (§3), starting points for calibration (validation/logic).

`city_congestion` (TomTom `metro` area, 2025):

| day | 00 | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 | 09 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mon | 0.09 | 0.08 | 0.09 | 0.09 | 0.08 | 0.09 | 0.14 | 0.49 | 0.73 | 0.53 | 0.40 | 0.41 | 0.45 | 0.45 | 0.44 | 0.42 | 0.51 | 0.77 | 0.63 | 0.33 | 0.21 | 0.17 | 0.14 | 0.12 |
| tue | 0.09 | 0.09 | 0.10 | 0.11 | 0.10 | 0.09 | 0.15 | 0.50 | 0.75 | 0.57 | 0.44 | 0.44 | 0.48 | 0.49 | 0.48 | 0.46 | 0.57 | 0.85 | 0.70 | 0.38 | 0.23 | 0.18 | 0.15 | 0.12 |
| wed | 0.09 | 0.09 | 0.10 | 0.11 | 0.09 | 0.09 | 0.14 | 0.50 | 0.73 | 0.55 | 0.44 | 0.43 | 0.47 | 0.49 | 0.47 | 0.46 | 0.57 | 0.86 | 0.71 | 0.40 | 0.24 | 0.18 | 0.16 | 0.12 |
| thu | 0.09 | 0.09 | 0.10 | 0.11 | 0.09 | 0.09 | 0.14 | 0.48 | 0.70 | 0.52 | 0.43 | 0.44 | 0.48 | 0.50 | 0.49 | 0.47 | 0.59 | 0.87 | 0.72 | 0.41 | 0.24 | 0.18 | 0.16 | 0.13 |
| fri | 0.10 | 0.09 | 0.09 | 0.09 | 0.08 | 0.08 | 0.14 | 0.44 | 0.59 | 0.45 | 0.43 | 0.47 | 0.53 | 0.57 | 0.56 | 0.54 | 0.62 | 0.79 | 0.60 | 0.36 | 0.24 | 0.19 | 0.17 | 0.15 |
| sat | 0.12 | 0.10 | 0.10 | 0.09 | 0.08 | 0.08 | 0.09 | 0.12 | 0.15 | 0.22 | 0.30 | 0.35 | 0.39 | 0.40 | 0.35 | 0.29 | 0.28 | 0.28 | 0.27 | 0.24 | 0.20 | 0.17 | 0.16 | 0.14 |
| sun | 0.11 | 0.10 | 0.09 | 0.08 | 0.07 | 0.07 | 0.08 | 0.09 | 0.11 | 0.14 | 0.18 | 0.22 | 0.26 | 0.28 | 0.26 | 0.25 | 0.27 | 0.28 | 0.27 | 0.22 | 0.18 | 0.16 | 0.14 | 0.11 |

| season | `season_factor` | dates |
|---|---|---|
| normal | 1.0 | rest of the year |
| summer | 0.68 | 1 Jul – 31 Aug |
| winter_holidays | 0.75 | 24 Dec – 3 Jan |

| road_type | `road_weight` |
|---|---|
| motorway | 0.8 |
| trunk | 1.2 |
| primary | 1.2 |
| secondary | 1.0 |
| tertiary | 0.8 |
| residential | 0.4 |
| service | 0.2 |
| other | 0.5 |

## Examples
- city_congestion 0.5, season `normal`, road_weight 1.0 → 1 / 1.5 = 0.67.
- `holiday`, 08:00 → uses `city_congestion[sun][8]`.

## Out of scope
- Per-street traffic data.
- A calendar of holidays (the scenario has a `holiday` flag, see scenarios/data).

## Open questions
- 
