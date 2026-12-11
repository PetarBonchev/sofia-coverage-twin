# weather/data — Weather from Open-Meteo

## Dependencies
- core/data/sources
- core/logic/travel-time/weather

## Input
- Open-Meteo hourly values for Sofia (one point, city centre): temperature (°C), precipitation (mm/h), snow depth (cm), visibility (m).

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
   - `fog`: visibility < `fog_visibility_max`.
6. If several are true, the one with the lowest factor in core/logic/travel-time/weather wins.
7. If none is true, the condition is `clear`.
8. A scenario with weather set by the user ignores this data.

## Examples
- Snow depth 5 cm, no precipitation, 2 days after snowfall → `snow`.
- 8 mm/h rain and visibility 300 m → whichever of `heavy_rain` and `fog` has the lower factor.

## Out of scope
- Different weather in different parts of the city.

## Open questions
- Research thresholds: `snow_depth_min`, `ice_temp_max`, `ice_lookback`, `ice_precip_min`, `heavy_rain_min`, `rain_min`, `fog_visibility_max`.
