---
id: P0-02
title: Server package, one parameters file with every default from the specs (including the TomTom table), pytest
specs: core/stack, scenarios/data
needs: P0-01
status: done
owner: claude
updated: 2026-12-11
---
Built: `sct.parameters` holds every spec parameter (incl. the TomTom 7×24 table) with default, unit and source spec, plus `resolve()` for scenario overrides; pytest runs in the api container.
