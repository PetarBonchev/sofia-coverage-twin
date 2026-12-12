---
id: P8-02
title: Jobs: newest change wins, no stacking, real progress
specs: core/stack, scenarios/data
needs: P8-01
status: building
owner: codex
updated: 2026-12-13
---
Owner: jobs stack on each other; runs sit at 0%.
Done when: the spec says how jobs are queued; a new change to a scenario cancels or supersedes its older unfinished jobs; identical jobs are shared, not repeated; progress moves in steps the user can see from the moment a job starts; no run shows 0% for more than a second unless it is truly waiting, and then it says what it waits for; tests cover it.
Profile target: queue the district preview ahead of area work and start progress on claim.
