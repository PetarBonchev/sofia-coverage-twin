---
id: P6-13
title: Data sources and Settings screens
specs: core/view/layout, core/data/stations, data-sync/data
needs: P5-02, P7-01
status: done
owner: claude
updated: 2026-12-11
shots: P6-13/data-sources.png, P6-13/settings.png
---
Built: Data sources screen (`/api/v1/data-sources`: every source with how, how often, age in warning colour when stale, status in words incl. last failure; kept versions; station check differences) and Settings screen (language switch kept in localStorage, base crews per station via `/api/v1/settings/crews/{id}`, applied to runs and part of the cache key); Vitest + Playwright.
