---
id: P9-05
title: Where free ambulance crews are (step 2)
specs: core/logic/ambulance-availability rules 3–5b, core/data/hospitals, core/data/population
needs: P9-03, P9-04
status: building
owner: codex
updated: 2026-12-13
---
Done when: free crews are at a receiving hospital (by share) or a recent patient's address drawn from population cells at the hour, or back at their station when no call reached them on the drive back; the hour curve is a Settings parameter (flat to start); scenario crews and busy marks apply; draws use a fixed seed; travel tables are precomputed per start point and reused across snapshots; a run stays within the time limits of research/performance.md; tests pass.
