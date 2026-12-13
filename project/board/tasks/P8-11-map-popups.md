---
id: P8-11
title: Popups on the map for places and stations
specs: core/view/map, coverage/view, population/view, scenarios/view
needs: P8-10
status: done
owner: codex
updated: 2026-12-13
shots: P8-11/place.png, P8-11/station.png
---
Owner: clicking on the map should open a popup at that place, for example with the data of every view for that square; clicking a station shows more about the station. Clicking outside, Esc and similar close the open popup.
Added location and station popups with real arrivals, population, district, local edits, coverage and crew actions. Tested all dismissal paths.
