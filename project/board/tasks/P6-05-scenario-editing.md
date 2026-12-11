---
id: P6-05
title: Scenario editing: time, weather, save, picker, This scenario list
specs: scenarios/data, core/view/layout (rule 2)
needs: P5-06, P4-02
status: done
owner: claude
updated: 2026-12-11
shots: P6-05/editing.png, P6-05/picker.png
---
Built: client scenario model and context (undoable edits, Ctrl+Z/Ctrl+Y), "This scenario" list with time (date, hour, holiday) and weather editors and change rows, name, save to `/api/v1/scenarios` with error line, scenario picker (new, open saved); Vitest + Playwright end to end against the API.
