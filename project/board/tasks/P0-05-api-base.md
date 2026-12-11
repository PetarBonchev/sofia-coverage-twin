---
id: P0-05
title: API base: pygeoapi under /api/v1, error format, jobs with status and progress, worker loop
specs: core/api/conventions
needs: P0-02, P0-04
status: done
owner: claude
updated: 2026-12-11
---
Built: pygeoapi mounted under /api/v1 (collections, process list); execution and /jobs routes on the job table with queued/running/done/failed and 0–1 progress; worker loop; every error is {code, message_key, params}; tests cover conventions rules 1, 2, 4–6.
