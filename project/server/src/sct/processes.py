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
    from sct.worker.state import cached
    _state()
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


def _state():
    from sct.worker.state import StateCache
    global STATE
    if STATE is None:
        STATE = StateCache()
    return STATE


def plain(x):
    """Dataclasses, numpy values and tuples to JSON values (NaN and inf to null)."""
    import dataclasses
    import math
    import numpy as np
    if dataclasses.is_dataclass(x) and not isinstance(x, type):
        return plain(dataclasses.asdict(x))
    if isinstance(x, dict):
        return {str(k): plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [plain(v) for v in x]
    if isinstance(x, np.ndarray):
        return plain(x.tolist())
    if isinstance(x, np.generic):
        x = x.item()
    if isinstance(x, float) and not math.isfinite(x):
        return None
    return x


def _scenario(raw):
    from sct import scenario as S
    try:
        return S.parse(raw)
    except S.ScenarioError as e:
        raise ProcessError(e.code, e.params)


def _cached_run(name: str, inputs: dict, ctx: Context, work) -> dict:
    """Run `work(state, scenario, crews)` with the result cache (core/stack rule 7)."""
    from sct import scenario as S
    from sct.station_settings import base_crews
    from sct.worker.state import cached
    s = _scenario(inputs.get("scenario"))
    crews = base_crews(ctx.conn)

    def go():
        try:
            return plain(work(_state().get(ctx.conn, ctx.data_version), s, crews))
        except S.ScenarioError as e:
            raise ProcessError(e.code, e.params)

    key = s.key(ctx.data_version) + (":crews=" + json.dumps(crews, sort_keys=True) if crews else "")
    result, hit = cached(ctx.conn, name, key, ctx.data_version, go)
    return {**result, "cached": hit}


def _whole_seconds(x):
    """Times (`*_s`) to whole seconds, half up, as the street times are."""
    import math
    if isinstance(x, dict):
        return {k: (math.floor(v + 0.5) if k.endswith("_s") and isinstance(v, (int, float)) and not isinstance(v, bool)
                    else _whole_seconds(v)) for k, v in x.items()}
    if isinstance(x, list):
        return [_whole_seconds(v) for v in x]
    return x


def _dispatch(inputs: dict, ctx: Context) -> dict:
    """Who goes to each incident, in list order (dispatch rules; scenarios/data rule 4)."""
    from sct import compute

    def work(state, s, crews):
        r = compute.run(ctx.conn, state, s, ctx.report, crews)
        incidents = s.to_json().get("incidents", [])
        return {"scenario": s.to_json(),
                "dispatches": _whole_seconds([{"incident": i, "location": incidents[i]["location"], **plain(d)}
                                              for i, d in enumerate(r.dispatches)]),
                "stations": [{"id": st.id, "service": st.service, "crews_free": st.crews_free}
                             for st in r.stations],
                **({"notices": r.notices} if r.notices else {})}
    return _cached_run("dispatch", inputs, ctx, work)


def _kpis(inputs: dict, ctx: Context) -> dict:
    """Every KPI for the city and each district (kpis/logic)."""
    from sct import compute

    def work(state, s, crews):
        r = compute.run(ctx.conn, state, s, ctx.report, crews)
        return {"scenario": s.to_json(), "kpis": compute.kpis(ctx.conn, state, r, s),
                **({"notices": r.notices} if r.notices else {})}
    return _cached_run("kpis", inputs, ctx, work)


def _side(conn, raw, default_version: str | None):
    """One compare side: {scenario_id} or {scenario, data_version?} → (data_version, Scenario)."""
    from sct import scenarios_store
    from sct.errors import ApiError
    if not isinstance(raw, dict):
        raise ProcessError("invalid_compare_side", {"side": raw})
    if "scenario_id" in raw:
        try:
            saved = scenarios_store.get(conn, raw["scenario_id"])
        except ApiError as e:
            raise ProcessError(e.code, e.params)
        return raw.get("data_version", saved["data_version"]), _scenario(saved["scenario"])
    return raw.get("data_version", default_version), _scenario(raw.get("scenario"))


def _compare(inputs: dict, ctx: Context) -> dict:
    """compare/logic: A against B; `b: "twin"` builds the unchanged twin (rules 3-4)."""
    from sct import compare as C, scenario as S
    from sct.station_settings import base_crews
    va, a = _side(ctx.conn, inputs.get("a"), ctx.data_version)
    if inputs.get("b") == "twin":
        try:
            vb, b = va, C.twin(a)
        except S.ScenarioError as e:
            raise ProcessError(e.code, e.params)
    else:
        vb, b = _side(ctx.conn, inputs.get("b"), ctx.data_version)
    for v in (va, vb):
        if v is None or not ctx.conn.execute("SELECT 1 FROM data_version WHERE id = %s", (v,)).fetchone():
            raise ProcessError("data_version_not_found", {"id": v})
    ctx.report(0.05)
    st = _state()
    try:
        out = C.compare(ctx.conn, (st.get(ctx.conn, va), a), (st.get(ctx.conn, vb), b), base_crews(ctx.conn))
    except S.ScenarioError as e:
        raise ProcessError(e.code, e.params)
    ctx.report(1.0)
    return plain({"data_version_a": va, "data_version_b": vb, "scenario_a": a.to_json(), "scenario_b": b.to_json(),
                  **out})


_SCENARIO_IN = {"scenario": {"title": "scenario", "schema": {"type": "object"}, "minOccurs": 0, "maxOccurs": 1},
                "scenario_id": {"title": "scenario_id", "schema": {"type": "string"}, "minOccurs": 0, "maxOccurs": 1}}

REGISTRY: dict[str, Process] = {
    "dispatch": Process(
        run=_dispatch,
        description="Which stations send crews to each incident, with arrival times",
        inputs=_SCENARIO_IN,
        outputs={"dispatches": {"title": "dispatches", "schema": {"type": "array"}}},
    ),
    "kpis": Process(
        run=_kpis,
        description="Every KPI for the city and each district under a scenario",
        inputs=_SCENARIO_IN,
        outputs={"kpis": {"title": "kpis", "schema": {"type": "object"}}},
    ),
    "compare": Process(
        run=_compare,
        description="KPIs, time differences and white-spot changes of scenario A against B",
        inputs={"a": {"title": "a", "schema": {"type": "object"}, "minOccurs": 1, "maxOccurs": 1},
                "b": {"title": "b", "schema": {"oneOf": [{"type": "object"}, {"const": "twin"}]},
                      "minOccurs": 1, "maxOccurs": 1}},
        outputs={"kpis": {"title": "kpis", "schema": {"type": "object"}}},
    ),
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
