# core/data/sources — Which data comes from where

Overview of all external data and what it is used for. Each source has its own loading spec.

| Data | Source | Used for |
|---|---|---|
| Roads: length, type, speed limit, one-way | OpenStreetMap | segment travel time |
| Nodes: traffic lights, roundabouts, crossings | OpenStreetMap | intersection delay |
| Ambulance and fire stations | the services' public lists, kept in the repo and checked against OpenStreetMap (core/data/stations) | start points |
| Hospitals | OpenStreetMap | candidate sites |
| All buildings | OpenStreetMap | fire coverage (what can burn) |
| Residents on a 100 m grid | GHS-POP (EU JRC) | fire coverage; base for people present |
| Residents per district, census 2021 | NSI | scaling GHS-POP to official totals |
| District borders | Sofiaplan (urbandata.sofia.bg) | scaling per district; KPIs per district (core/data/districts) |
| Day/night population ratio per month, 1 km grid | ENACT-POP (EU JRC) | people present → ambulance coverage |
| Congestion by day of week and hour | TomTom Traffic Index | time-of-day slowdown |
| Current weather and forecast | Open-Meteo | weather factor |
| Bus and trolleybus positions, 45 s | Sofia public transport archive (Zenodo, CC BY 4.0) | validation only (validation/logic) |
| Recorded car drives | GPX files | validation only (validation/logic) |

Values that come from research, not from a data source, are parameters in the specs that use them.
