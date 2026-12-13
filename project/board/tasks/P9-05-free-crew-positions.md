---
id: P9-05
title: Where free ambulance crews are (step 2)
specs: core/logic/ambulance-availability rules 3–5, core/data/hospitals, core/data/population
needs: P9-03, P9-04
status: todo
owner:
updated: 2026-12-13
---
Done when: free crews start at their station, a receiving hospital (by share) or a recent patient's address drawn from population cells at the hour; travel tables are precomputed per start point and reused across snapshots; a run stays within the time limits of research/performance.md; tests pass.
