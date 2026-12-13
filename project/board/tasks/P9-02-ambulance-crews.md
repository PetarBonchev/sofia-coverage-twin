---
id: P9-02
title: Ambulance crews on duty and station list check
specs: core/data/stations rule 6, core/logic/ambulance-availability
needs:
status: building
owner: codex
updated: 2026-12-13
---
Done when: `ambulance_crews_on_duty` (30) is a parameter shown in Settings and split over the ambulance stations; the station list is checked against the service's central base and substations (sources noted in the repo list); coverage runs use the new crews; tests pass.
