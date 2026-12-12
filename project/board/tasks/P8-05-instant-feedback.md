---
id: P8-05
title: Every action answers at once
specs: core/view/usability, scenarios/view
needs: P8-02
status: building
owner: codex
updated: 2026-12-13
---
Owner, most important: the user clicks or does something and for most things does not know what is going on. They need to see at once that the action registered, even before the result is computed.
Done when: core/view/usability says that every action shows a visible response within 100 ms; every action on the map and in the panels (stations, crews, works, districts, incidents, recommend, time, weather, view and service changes) shows at once what was done and that results are on the way, on the map where it happened and in the panel, with progress and the step being worked on; Playwright checks each action.
