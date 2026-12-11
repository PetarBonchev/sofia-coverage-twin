# weather/data — Weather from Open-Meteo

## Dependencies
- core/data/sources
- core/logic/travel-time/weather

## Input
- Open-Meteo hourly values for Sofia (one point, city centre, requested with `elevation=550` so the grid is corrected to the city's height): `temperature_2m` (°C), `precipitation` (mm in the past hour), `snow_depth` (m), `weather_code` (WMO).

## Output
- One weather condition per hour: `clear`, `rain`, `heavy_rain`, `snow`, `ice`, `fog`.

## Rules
### Sync
1. Every `weather_refresh` (parameter, default 6 h), the hourly forecast for the next 7 days is fetched and replaces the stored forecast for those hours.
2. For hours in the past, the Open-Meteo archive (actual weather) is used.
3. For hours beyond the forecast, there is no data; the condition is `clear`.
4. Each stored value keeps the time it was fetched.

### Condition per hour
5. Each condition is true or false for the hour:
   - `snow`: snow depth ≥ `snow_depth_min`.
   - `ice`: temperature ≤ `ice_temp_max` and precipitation in the last `ice_lookback` hours ≥ `ice_precip_min`.
   - `heavy_rain`: precipitation ≥ `heavy_rain_min`.
   - `rain`: precipitation ≥ `rain_min`.
   - `fog`: `weather_code` is 45 or 48 (the archive has no visibility, so fog is taken from the weather code for both past and future hours).
6. If several are true, the one with the lowest factor in core/logic/travel-time/weather wins.
7. If none is true, the condition is `clear`.
8. A scenario with weather set by the user ignores this data.
9. Thresholds (project/research/parameters.md (§4), starting points for calibration (validation/logic).):

   | threshold | default |
   |---|---|
   | `snow_depth_min` | 0.02 m |
   | `ice_temp_max` | 0 °C |
   | `ice_lookback` | 12 h |
   | `ice_precip_min` | 0.5 mm (sum over the lookback) |
   | `heavy_rain_min` | 7.6 mm/h |
   | `rain_min` | 0.5 mm/h |

## Examples
- Snow depth 0.05 m, no precipitation, 2 days after snowfall → `snow`.
- 8 mm/h rain and weather code 45 → `heavy_rain` (0.85 is lower than fog's 0.90).

## Out of scope
- Different weather in different parts of the city.

## Open questions
- 
