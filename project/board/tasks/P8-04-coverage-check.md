---
id: P8-04
title: Check coverage colours near several stations
specs: coverage/view, core/view/time-scale, core/logic/routing
needs:
status: done
owner: codex
updated: 2026-12-13
shots: P8-04/areas.png
---
Owner (screenshot of the areas view): only one area around a station is orange, while another spot with two stations close together is not. Either a drawing bug, a result not yet computed, or a real bug.
Cleared superseded area grids, guarded late painting and distinguished the selected service. Two-station tests verified minimum times on streets and cells.
