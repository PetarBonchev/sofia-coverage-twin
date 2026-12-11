---
id: P1-06
title: Station list in the repo and the OSM check
specs: core/data/stations
needs: P1-01
status: done
owner: claude
updated: 2026-12-11
---
Built: repo list `server/data/stations.json` (fire 01–09, ambulance base + Нови Искър, OSM locations); `sct.data.stations` stores it per data version and the OSM check (matched / list_only / osm_only within match_radius) after each sync. Open points in Q4.
