---
id: P8-06
title: Placing a district: loading on the map, gates, notices
specs: future-district/data, scenarios/view
needs: P8-05
status: building
owner: codex
updated: 2026-12-13
---
Owner (screenshot): a placed district shows as an empty square with a few dots and sits like that for a long time; the user does not understand what is going on. The panel lists "Gate N has no street within reach" for 25 gates in one long red paragraph.
Done when: the placed square shows a loading indicator on the map until its roads and buildings are drawn; the buildings and roads appear, not just dots; why so many gates had no street within reach is found (bug or a real empty place) and fixed or explained; notices are summed up in one short line ("25 of 30 gates not connected") with details on demand; Playwright covers it on real Sofia.
