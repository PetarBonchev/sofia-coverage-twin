---
id: P2-03
title: Routing: from all stations at once, cutoff, ties, times per street
specs: core/logic/routing
needs: P2-01, P2-02, P1-06
status: done
owner: claude
updated: 2026-12-11
---
Built: `sct.logic.routing`: one multi-source Dijkstra (scipy) from all free stations via virtual sources, turnout, cutoff/unreachable status, rule-7 ties by rank offset, point and street times (street = time at its midpoint), paths. Full city run (Sofia, one service, Mon 08:00, incl. 133k building times): 0.48 s.
