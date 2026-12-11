# core/logic/travel-time/weather — Slowdown by weather

## Dependencies
- none

## Input
- Weather condition.

## Output
- `weather` factor, between 0 and 1.0.

## Rules
1. Condition is one of: `clear`, `rain`, `heavy_rain`, `snow`, `ice`, `fog`.
2. The factor is the same for all segments.
3. Values: project/research/parameters.md (§4), starting points for calibration (validation/logic).

| condition | factor |
|---|---|
| clear | 1.0 |
| rain | 0.92 |
| heavy_rain | 0.85 |
| snow | 0.75 |
| ice | 0.70 |
| fog | 0.90 |

## Examples
- `clear` → 1.0.

## Out of scope
- Mapping Open-Meteo data to a condition (weather/data).
- Different weather in different parts of the city.

## Open questions
- 
