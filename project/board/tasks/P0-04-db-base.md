---
id: P0-04
title: Database base: data versions, provenance fields, jobs table
specs: data-sync/data, core/api/conventions
needs: P0-01
status: done
owner: claude
updated: 2026-12-11
---
Built: SQL migrations (run at api start) for source_fetch (provenance), data_version + members, scenario, job; `sct.db.versions` creates and prunes versions; tests cover data-sync rules 2–4 and 7.
