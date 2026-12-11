---
id: P4-02
title: API: save and load scenarios, coverage job returning times per street
specs: core/api/conventions, scenarios/data, core/stack
needs: P2-03, P2-04
status: done
owner: claude
updated: 2026-12-11
---
Built: `/api/v1/scenarios` (POST save with name and data version, GET list, GET/PATCH/DELETE by id `sN`, errors in the conventions format); coverage jobs take `scenario_id` and run on the saved data version, returning {street_id: time_s} per service.
