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

| condition | factor |
|---|---|
| clear | 1.0 |
| rain | research |
| heavy_rain | research |
| snow | research |
| ice | research |
| fog | research |

## Examples
- `clear` → 1.0.

## Out of scope
- Mapping Open-Meteo data to a condition (weather data spec).
- Different weather in different parts of the city.

## Open questions
- Research the factors per condition.
