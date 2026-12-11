---
id: P0-01
title: Repo layout and Docker Compose with the five services (db, api, worker, sync, tiles)
specs: core/stack
needs: 
status: done
owner: claude
updated: 2026-12-11
---
Built: Docker Compose with db (PostGIS), api (Starlette, /api/v1/health), worker and sync (heartbeat checks), tiles (Martin); all five report healthy. Layout in README.md; .env.example lists secrets.
