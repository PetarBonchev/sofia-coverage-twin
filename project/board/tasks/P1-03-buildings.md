---
id: P1-03
title: Buildings
specs: core/data/buildings
needs: P1-01
status: done
owner: claude
updated: 2026-12-11
---
Built: `sct.data.buildings` reads every OSM building area (ways and multipolygons) as a centroid point with type, levels, start_date and footprint; districts assigned by centre with the smaller-id border rule; loaded after each OSM sync (Sofia: 133k). Snapping (rule 3) is P2-02.
