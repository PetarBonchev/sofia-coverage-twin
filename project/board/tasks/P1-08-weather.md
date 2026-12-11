---
id: P1-08
title: Weather: forecast, archive, condition per hour
specs: weather/data, core/logic/travel-time/weather
needs: P0-04
status: done
owner: claude
updated: 2026-12-11
---
Built: `sct.data.weather` fetches the 7-day Open-Meteo forecast every weather_refresh (archive for past hours), stores one row per hour with its fetch, and derives the condition per hour (thresholds, 12 h ice lookback, lowest factor wins, clear without data, user weather wins); tested on recorded answers; runs in the sync service.
