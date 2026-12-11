---
id: P2-05
title: Dispatch of crews to incidents
specs: core/logic/dispatch
needs: P2-03, P2-04
status: done
owner: claude
updated: 2026-12-11
---
Built: `sct.logic.dispatch`: one reverse Dijkstra from the snapped incident gives every station's time (turnout, walks) and route; crews taken fastest first with tie rules, cutoff/unreachable stations skipped, missing crews and full arrival; returns crews taken so later incidents and coverage use the remaining free crews.
