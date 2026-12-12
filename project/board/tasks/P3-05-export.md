---
id: P3-05
title: Export: PDF report, CSV, link, GeoPackage
specs: export/logic
needs: P3-01, P3-02
status: done
owner: claude
updated: 2026-12-12
---
Built: sct.export makes the PDF report (DejaVu, Cyrillic), the share link, the CSV and a GeoPackage with all layers; GDAL (the library QGIS uses) reads it in the tests.
