---
id: P8-03
title: Faster results: caches and precomputed tables
specs: core/logic/routing, core/logic/dispatch, coverage/view, population/view
needs: P8-01
status: building
owner: codex
updated: 2026-12-13
---
Owner: the backend should mainly be faster; use caches, precomputed tables, dynamic programming, whatever fits.
Done when: the slow steps found in P8-01 are cut with precomputed tables per data version (for example times from every station, snapping of grid cells to streets), cached results per scenario and time, and cached views so switching views does not compute again; the before/after numbers are in `research/performance.md`; results are the same as before (tests compare them).
Profile target: reuse district construction and snapping and omit unused station assignments.
