# Features

Each feature is a folder in `specs/`. Shared logic used by several features lives in `specs/core/`.

| Folder | Feature |
|---|---|
| `data-sync` | Keep data up to date (OSM, population, weather) |
| `candidate-sites` | Places where a station can be built |
| `time-of-day` | Set day type, hour, season |
| `weather` | Set weather (live from Open-Meteo or chosen by the user) |
| `works` | Close or slow a street |
| `future-district` | Add new buildings and roads |
| `stations` | Add, move or remove a station |
| `busy-crews` | Mark crews as unavailable |
| `population` | Day and night population |
| `coverage` | See travel time per cell and white spots |
| `recommend` | Recommend station locations |
| `kpis` | Share of people reached in time, average time and other indicators |
| `scenarios` | Calculate a scenario |
| `compare` | Compare two scenarios |
| `export` | Export data and reports |

## Notes
- `export` is built together with each feature, not as a separate step.
- `future-district` and `data-sync` share the same functions for adding buildings and roads.

## Out of scope
- 112 call handling.
- Hospital bed availability.
- Live vehicle tracking.
- Per-street live traffic.
