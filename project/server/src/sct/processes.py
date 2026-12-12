"""Registry of computations the worker runs (OGC API Processes)."""
from __future__ import annotations

import json

import time
from dataclasses import dataclass, field
from typing import Any, Callable

import psycopg

from sct.errors import ProcessError


@dataclass
class Context:
    conn: psycopg.Connection
    data_version: str | None
    report: Callable[[float], None]   # progress 0..1


@dataclass
class Process:
    run: Callable[[dict, Context], dict]
    description: str
    inputs: dict = field(default_factory=dict)
    outputs: dict = field(default_factory=dict)
    needs_data: bool = True           # takes a data_version (conventions rule 4)


def _sleep(inputs: dict, ctx: Context) -> dict:
    steps = int(inputs.get("steps", 3))
    delay_s = float(inputs.get("delay_s", 0.05))
    for i in range(steps):
        if inputs.get("fail_at") == i:
            raise ProcessError("sleep_failed", {"step": i})
        time.sleep(delay_s)
        ctx.report((i + 1) / steps)
    return {"steps": steps}


STATE = None   # set by the worker: sct.worker.state.StateCache


def _coverage(inputs: dict, ctx: Context) -> dict:
    """Times per street for both services (core/stack rule 5), cached per
    scenario and data version (rule 7)."""
    from sct import compute, scenario as S
    from sct.worker.state import StateCache, cached
    global STATE
    if STATE is None:
        STATE = StateCache()
    try:
        s = S.parse(inputs.get("scenario"))
    except S.ScenarioError as e:
        raise ProcessError(e.code, e.params)

    from sct.station_settings import base_crews
    crews = base_crews(ctx.conn)          # Settings change results, so they are part of the key

    def work():
        state = STATE.get(ctx.conn, ctx.data_version)
        try:
            r = compute.run(ctx.conn, state, s, ctx.report, crews)
        except S.ScenarioError as e:
            raise ProcessError(e.code, e.params)
        out = {"scenario": s.to_json(), "weather": r.conditions.weather,
               "street_time_s": {svc: compute.street_times_json(state, r, svc) for svc in compute.SERVICES}}
        if r.notices:                     # future-district/data rules 11-12
            out["notices"] = r.notices
        return out

    key = s.key(ctx.data_version) + (":crews=" + json.dumps(crews, sort_keys=True) if crews else "")
    result, hit = cached(ctx.conn, "coverage", key, ctx.data_version, work)
    return {**result, "cached": hit}


REGISTRY: dict[str, Process] = {
    "coverage": Process(
        run=_coverage,
        description="Times per street for both services under a scenario",
        inputs={"scenario": {"title": "scenario", "schema": {"type": "object"}, "minOccurs": 0, "maxOccurs": 1}},
        outputs={"street_time_s": {"title": "street_time_s", "schema": {"type": "object"}}},
    ),
    "sleep": Process(
        run=_sleep,
        description="Test process: waits in steps and reports progress",
        inputs={
            "steps": {"title": "steps", "schema": {"type": "integer"}, "minOccurs": 0, "maxOccurs": 1},
            "delay_s": {"title": "delay_s", "schema": {"type": "number"}, "minOccurs": 0, "maxOccurs": 1},
            "fail_at": {"title": "fail_at", "schema": {"type": "integer"}, "minOccurs": 0, "maxOccurs": 1},
        },
        outputs={"steps": {"title": "steps", "schema": {"type": "integer"}}},
        needs_data=False,
    ),
}
