# product/traceability — Course requirements and D2/D3 promises

Where each requirement of the course and each promise of D2 (scope) and D3 (plan) is handled. Changes from D2/D3 are named.

## Course requirements

| requirement | specs |
|---|---|
| Problem and goals: object, borders, users, decisions, measurable KPIs, baseline | product/overview, kpis/logic (KPIs, baseline, targets) |
| Architecture: components, interfaces, reasons for the technology | core/stack, core/api/conventions |
| Data: at least 3 sources, ingestion, harmonisation, quality, refresh rate | core/data/sources, data-sync/data, core/data/*, core/data/quality |
| Digital representation: objects, properties, relations, dynamic state | core/data/road-network, core/data/buildings, core/data/population, core/data/stations, scenarios/data, live/logic |
| What-if scenarios compared with a baseline by KPI | scenarios/data, compare/logic, kpis/logic |
| Recommendations based on KPIs and constraints, explainable | recommend/logic (rules 7–10), candidate-sites/data |
| Interactive interface: maps, dashboards, charts | core/view/*, coverage/view, population/view, scenarios/view |
| At least one OGC standard | OGC API Features and Processes (core/api/conventions), GeoPackage (export/logic) |
| The full flow from real data to a decision | quality/acceptance |
| Individual contribution of each member | the D4 documentation (not a spec) |

## D2 promises

| promise | specs | change |
|---|---|---|
| KPIs: share within 8 and 15 min (ambulance), 10 min (fire), weighted average, 90th percentile, people in white spots; limits editable | kpis/logic | ambulance weighs people present by hour, fire weighs residents |
| Baselines: empty roads, rush hour, snow | compare/logic rule 5 | `now` added |
| White spots cut by one fifth with at most 2 stations | kpis/logic T1 | — |
| Times within 20% of Google Maps | kpis/logic T2, validation/logic | aim now around 15% median, on recorded car drives: Google's terms forbid keeping its times |
| One scenario under half a minute | — | dropped: no time limit; speed is measured, not targeted |
| At least 3 sources: OSM, NSI and Sofiaplan, Open-Meteo | core/data/sources | GHS-POP, ENACT-POP and TomTom added |
| Stations checked against the services' public lists | core/data/stations | the repo list decides |
| Population spread over a grid by residential buildings | core/data/population | 100 m GHS-POP points scaled to NSI; no grid |
| Add, remove, move a station; close a street or bridge; rush hour; snow; busy crews | scenarios/data | — |
| Recommendations respect available crews and possible sites, with an explanation of people gained and KPIs improved | recommend/logic, candidate-sites/data | — |
| Data through OGC API Features, scenarios through OGC API Processes | core/api/conventions | — |
| Weather every hour, roads and stations weekly | data-sync/data, live/logic | weather fetched every 6 h; the live coverage is recalculated every hour |
| Every value keeps where and when it was taken | data-sync/data rule 7, core/data/quality (kpis/logic T3) | — |
| Dispatchers can temporarily move a free crew | scenarios/data (set crews), recommend/logic `move` | — |

## D3 promises

| promise | specs | change |
|---|---|---|
| Components: data loading, storage, analysis, API, web client | core/stack | worker, sync and tiles services named |
| PostGIS, pygeoapi, MapLibre, Docker Compose | core/stack | SciPy routing, HiGHS, React, Martin added |
| Rush hour from TomTom, Google Maps only for checking (now buses and car drives) | core/logic/travel-time/time-of-day, validation/logic | — |
