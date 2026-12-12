---
id: P8-10
title: Task modes: the screen shows only what the task needs
specs: core/view/layout, scenarios/view
needs: P8-05
status: building
owner: codex
updated: 2026-12-13
---
Owner: a lot is on the screen at once, things are all over the place, and nothing shows what to do. The user should pick on the left what they want to do now (for example add buildings, change conditions, change stations), and the map, the buttons and the left panel change to only the tools for that.
Done when: core/view/layout is rewritten around task modes (which modes, what each shows and hides, how to switch); the client follows it; the always-visible tool bar and strips are replaced by the tools of the current mode; Playwright covers switching and each mode; screenshots.
