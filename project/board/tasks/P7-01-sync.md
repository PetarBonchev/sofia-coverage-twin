---
id: P7-01
title: Sync schedule, version keeping, re-download, failures
specs: data-sync/data
needs: P1-01, P1-08
status: done
owner: claude
updated: 2026-12-11
shots: P7-01/data-ages.png
---
Built: sync schedule as a tested function (OSM Monday 03:00 weekly, weather every 6 h, install run); one OSM pipeline incl. once-only sources; `sct.sync.reload` for hand reloads; gone versions re-downloaded from dated Geofabrik extracts in the worker, else newest + `data_version_gone` notice; failed syncs recorded; `/api/v1/data-status` and the Data section with ages in the warning colour when stale.
