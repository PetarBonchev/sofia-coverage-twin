---
id: Q3
status: answered
blocks: P1-04
asked: 2026-12-11
answer: Both files are committed in server/data/districts (see its README for sources). Borders from api.sofiaplan.bg/datasets/350, which answers scripts; census from the NSI Sofia census press release, table 2. Names match, total 1,274,290.
---
The districts loader is built and tested (`server/src/sct/data/districts.py`), but the two source files could not be fetched:

- Sofiaplan (urbandata.sofia.bg) sits behind a bot challenge, so a script cannot download the district borders.
- NSI census 2021 residents per Sofia district: not on nsi.bg or census2021.bg; the census handbook has no district table, and InfoStat is "temporarily restricted".

The loader needs `server/data/districts/borders.geojson` (24 features, Bulgarian name in `name`) and `server/data/districts/census_2021.csv` (`name_bg,residents_2021`).

Options:
1. The owner downloads both by hand (Sofiaplan district borders; NSI census 2021 by district) and commits them in that folder.
2. Borders from OSM instead (the 24 "Район …" relations are in the extract); census numbers still by hand.
3. Both from OSM: borders, plus the `population` tag where it exists (not census 2021, often missing).

Recommendation: 1, as the spec says. If Sofiaplan stays unreachable, 2.
