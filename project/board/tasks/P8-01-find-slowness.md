---
id: P8-01
title: Find why views lag and scenarios sit at 0%
specs: core/stack, core/logic/routing, coverage/view
needs:
status: building
owner: codex
updated: 2026-12-13
---
Owner: views lag, jobs seem to stack on each other, and scenario runs sit at 0% for a long time.
Done when: on the real Sofia data, the time of each step (job wait in the queue, graph load, routing, result storage, API, tiles, client draw) is measured for a scenario run, a view switch and a district placement; the causes are written in `research/performance.md` with numbers, and P8-02 and P8-03 are adjusted to what was found.
