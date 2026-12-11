---
id: P2-07
title: Road graph kept in worker memory; results cached by scenario hash
specs: core/stack (rules 6–7)
needs: P2-03, P0-05
status: building
owner: claude
updated: 2026-12-11
---
Done when: A repeated scenario returns the stored result; the graph reloads only on a new data version; tests cover both.
