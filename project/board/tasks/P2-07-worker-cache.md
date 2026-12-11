---
id: P2-07
title: Road graph kept in worker memory; results cached by scenario hash
specs: core/stack (rules 6–7)
needs: P2-03, P0-05
status: done
owner: claude
updated: 2026-12-11
---
Built: worker `StateCache` keeps graph, snapper and stations of one data version in memory and reloads only on a new version; `result_cache` table keyed by sha256(process, scenario, data version); new `coverage` process (incidents dispatched in order, then routing) returns {street_id: time_s} per service. Sofia: first run ~5 s incl. graph load, repeat served from cache.
