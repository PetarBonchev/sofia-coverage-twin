---
id: P1-04
title: Districts: Sofiaplan borders joined to NSI census totals
specs: core/data/districts
needs: P0-04
status: done
owner: claude
updated: 2026-12-11
---
Built: loader joins the bundled Sofiaplan borders (dataset 350) and NSI 2021 counts by name (24 districts, 1,274,290 residents, official transliteration); sync loads them once before buildings; live: 133,372 of 133,377 buildings get a district.
