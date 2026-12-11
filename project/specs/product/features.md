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
| `coverage` | See travel time per street and area, and white spots |
| `recommend` | Recommend station locations |
| `kpis` | Share of people reached in time, average time and other indicators |
| `scenarios` | Calculate a scenario |
| `compare` | Compare two scenarios |
| `live` | Coverage now and for the next 24 hours, with alerts |
| `export` | Export data and reports |

## Out of scope
- 112 call handling.
- Hospital bed availability.
- Live vehicle tracking.
- Per-street live traffic.
