---
id: P1-01
title: Download the Geofabrik extract and cut it to Sofia Municipality
specs: data-sync/data, core/data/sources
needs: P0-04
status: done
owner: claude
updated: 2026-12-11
---
Built: `sct.sync.osm` downloads the Geofabrik extract (md5 checked), cuts it with osmium to Sofia Municipality (relation 7276261), stores it as a data version with fetch provenance and boundary; runs at install and weekly, prunes old versions; tests use the Oborishte sample.
