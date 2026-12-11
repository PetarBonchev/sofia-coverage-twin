---
id: P0-01
title: Repo layout and Docker Compose with the five services (db, api, worker, sync, tiles)
specs: core/stack
needs: 
status: building
owner: claude
updated: 2026-12-11
---
Done when: `docker compose up` starts all five services and each passes a health check; the layout is described in the repo README; `.env.example` lists every secret by name and `.env` is git-ignored.
