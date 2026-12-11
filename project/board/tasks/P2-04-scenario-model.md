---
id: P2-04
title: Scenario model: fields, defaults, day type, season, applying changes
specs: scenarios/data
needs: P2-01, P1-06
status: done
owner: claude
updated: 2026-12-11
---
Built: `sct.scenario`: parse API JSON into a Scenario with defaults (now to the hour, live weather, no changes), validation with error codes, day type/month/season in Sofia time, station changes applied in order (add/move/remove/set crews and busy), travel-time conditions with works, cache key.
