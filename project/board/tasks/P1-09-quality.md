---
id: P1-09
title: Data quality checks on every load
specs: core/data/quality
needs: P1-02, P1-03, P1-04, P1-05, P1-06, P1-08
status: done
owner: claude
updated: 2026-12-12
---
Built: sct.data.quality runs the spec's checks in the OSM pipeline and the district, population and weather loaders; a fail drops the load, and every check is stored in quality_report.
