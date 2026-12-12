---
id: P8-04
title: Check coverage colours near several stations
specs: coverage/view, core/view/time-scale, core/logic/routing
needs:
status: building
owner: codex
updated: 2026-12-13
---
Owner (screenshot of the areas view): only one area around a station is orange, while another spot with two stations close together is not. Either a drawing bug, a result not yet computed, or a real bug.
Done when: the cause is found and fixed; places within the limit of any station are coloured as within the limit in both views; a test on the test city covers two stations close together; if it was a result still computing, P8-05 shows that clearly.
