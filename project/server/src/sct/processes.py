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
    job_id: str | None = None
    pause: Callable[[], Any] = lambda: None      # let waiting interactive jobs run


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


def _weather_key(ctx, s):
    from sct.compute import resolve_weather
    return s.key(ctx.data_version) + ":" + resolve_weather(ctx.conn, s, s.params())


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
        if r.fleet:
            from sct.fleet import street_chances
            out["street_chance"] = street_chances(r)
            out["busy_share"] = r.fleet.busy
            out["limits"] = r.params["limit_s"]
        if r.notices:                     # future-district/data rules 11-12
            out["notices"] = r.notices
        return out

    key = _weather_key(ctx, s) + (":crews=" + json.dumps(crews, sort_keys=True) if crews else "")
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


def _cached_run(name: str, inputs: dict, ctx: Context, work, extra_key: str = "") -> dict:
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

    key = _weather_key(ctx, s) + (":crews=" + json.dumps(crews, sort_keys=True) if crews else "") + extra_key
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


def _route_lines(conn, data_version: str, dispatches: list[dict]) -> None:
    """scenarios/view rules 1-2: each route also as a line, [[lon, lat], …] from the station
    to the incident, joined from its directed segments. Segments of drawn roads (additions)
    are not stored, so they are left out of the line."""
    ids = {x for d in dispatches for svc in ("ambulance", "fire")
           for r in (*d[svc]["assigned"], *d[svc]["stations"]) for x in r["route"]}
    geo = {i: json.loads(g)["coordinates"] for i, g in conn.execute(
        "SELECT id, ST_AsGeoJSON(geom, 6) FROM data.road_segment WHERE data_version = %s AND id = ANY(%s)",
        (data_version, list(ids)))} if ids else {}
    for d in dispatches:
        for svc in ("ambulance", "fire"):
            for r in (*d[svc]["assigned"], *d[svc]["stations"]):
                line: list = []
                for x in r["route"]:
                    for c in geo.get(x, []):
                        if not line or line[-1] != c:
                            line.append(c)
                r["line"] = line


def _dispatch(inputs: dict, ctx: Context) -> dict:
    """Who goes to each incident, in list order (dispatch rules; scenarios/data rule 4)."""
    from sct import compute

    def work(state, s, crews):
        r = compute.run(ctx.conn, state, s, ctx.report, crews)
        incidents = s.to_json().get("incidents", [])
        dispatches = _whole_seconds([{"incident": i, "location": incidents[i]["location"], **plain(d)}
                                     for i, d in enumerate(r.dispatches)])
        _route_lines(ctx.conn, state.data_version, dispatches)
        return {"scenario": s.to_json(), "dispatches": dispatches,
                "stations": [{"id": st.id, "service": st.service, "crews_free": st.crews_free,
                              "location": [round(st.lon, 7), round(st.lat, 7)]} for st in r.stations],
                **({"notices": r.notices} if r.notices else {})}
    return _cached_run("dispatch", inputs, ctx, work)


def _additions(inputs: dict, ctx: Context) -> dict:
    """future-district/data on the map: the placed presets, buildings and roads with the
    access roads made for them (rules 9-10), their gates and the notices (rules 11-12)."""

    def work(state, s, crews):
        if not s.additions:
            return {"scenario": s.to_json(), "roads": [], "buildings": [], "gates": [], "notices": []}
        p = s.params()
        ad = state.district(ctx.conn, s.additions, p)
        ctx.report(0.9)
        return {"scenario": s.to_json(), "roads": ad.roads, "gates": ad.gates, "notices": ad.notices,
                "buildings": [{"addition": b["addition"], "building_type": b["building_type"], "levels": b["levels"], "footprint_m2": b["footprint_m2"],
                               "location": [round(b["lon"], 7), round(b["lat"], 7)]} for b in ad.buildings]}
    return _cached_run("additions", inputs, ctx, work, extra_key=":levels")


def _kpis(inputs: dict, ctx: Context) -> dict:
    """Every KPI for the city and each district (kpis/logic), with district names.
    `baseline` (kpis/logic rule 7: a reference scenario name, or a scenario) adds
    `baseline`: its name, scenario and the KPI table of this scenario against it."""
    from sct import compare as C, compute
    from sct.logic import kpis as K
    base_in = inputs.get("baseline")
    base = None
    if base_in is not None:
        if isinstance(base_in, str):
            if base_in not in C.REFERENCES:
                raise ProcessError("invalid_input", {"field": "baseline"})
            base = (base_in, _scenario(C.reference_scenarios()[base_in]))
        else:
            base = ("scenario", _scenario(base_in))

    def work(state, s, crews):
        r = compute.run(ctx.conn, state, s, ctx.report, crews)
        k = compute.kpis(ctx.conn, state, r, s, rounded=False)
        names = {str(i): {"bg": bg, "en": en} for i, bg, en in ctx.conn.execute(
            "SELECT id, name_bg, name_en FROM version_district WHERE data_version = %s", (state.data_version,))}
        out = {"scenario": s.to_json(), "kpis": K.rounded(k), "district_names": names,
               **({"notices": r.notices} if r.notices else {})}
        if base:
            kb = compute.scenario_kpis(ctx.conn, state, base[1], crews)
            out["baseline"] = {"name": base[0], "scenario": base[1].to_json(),
                               "kpis": C.kpi_table({"city": k["city"], "districts": k["districts"]},
                                                   {"city": kb["city"], "districts": kb["districts"]})}
        return out

    extra = "" if base is None else ":baseline=" + _weather_key(ctx, base[1])
    return _cached_run("kpis", inputs, ctx, work, extra_key=extra)


def _side(conn, raw, default_version: str | None):
    """One compare side: {scenario_id}, {reference} or {scenario, data_version?} → (data_version, Scenario)."""
    from sct import scenarios_store
    from sct.errors import ApiError
    if not isinstance(raw, dict):
        raise ProcessError("invalid_compare_side", {"side": raw})
    if "reference" in raw:                                      # rule 5: a ready-made reference scenario
        from sct.compare import reference_scenarios
        refs = reference_scenarios()
        if raw["reference"] not in refs:
            raise ProcessError("invalid_compare_side", {"side": raw["reference"]})
        return raw.get("data_version", default_version), _scenario(refs[raw["reference"]])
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


def _live(inputs: dict, ctx: Context) -> dict:
    """live/logic rules 1-3: the hourly run of now and the next 24 hours (submitted by the sync service)."""
    from datetime import datetime
    from sct import live, scenario as S
    from sct.parameters import defaults
    from sct.station_settings import base_crews
    now = datetime.fromisoformat(inputs["now"]) if inputs.get("now") else datetime.now(S.SOFIA)
    state = _state().get(ctx.conn, ctx.data_version)
    return plain(live.run_hour(ctx.conn, state, now, defaults(), base_crews(ctx.conn), ctx.report, ctx.pause))


def _areas(inputs: dict, ctx: Context) -> dict:
    """coverage/view rule 2: the time of every map cell, for both services."""
    from sct import areas, compute

    def work(state, s, crews):
        r = compute.run(ctx.conn, state, s, ctx.report, crews)
        return {"scenario": s.to_json(), **areas.grid(ctx.conn, state, r)}
    return _cached_run("areas", inputs, ctx, work)


def _population(inputs: dict, ctx: Context) -> dict:
    """population/view: the heat map surface for the scenario's time, both modes, fixed band edges."""
    import numpy as np
    from sct import compute, population_view as PV
    from sct.worker.state import cached
    s = _scenario(inputs.get("scenario"))
    state = _state().get(ctx.conn, ctx.data_version)
    p = s.params()

    def compute_edges():
        pts = compute.kpi_base(ctx.conn, state)["points"]
        r, day, inside, nx, ny, _ = PV.raster(ctx.conn, state, pts, float(p["area_cell_m"]))
        sg = p["population_smooth_cells"]
        return PV.edges(PV.smooth(r, nx, ny, sg), np.stack([PV.smooth(day[m], nx, ny, sg) for m in range(12)]), inside, p)

    def edges_cache():          # rule 5: fixed per data version, computed once
        return cached(ctx.conn, "population_bands", "edges", ctx.data_version, compute_edges)[0]

    out, _ = cached(ctx.conn, "population", s.key(ctx.data_version), ctx.data_version,
                    lambda: PV.view(ctx.conn, state, s, p, edges_cache=edges_cache))
    return {"scenario": s.to_json(), "month": s.month, "hour": s.hour, "day_type": s.day_type, **out}


def _recommend(inputs: dict, ctx: Context) -> dict:
    """recommend/logic: the optimal stations, their real spots and the explanation."""
    from sct import recommend as RC
    service, mode = inputs.get("service"), inputs.get("mode", "add")
    try:
        params = _scenario(inputs.get("scenario")).params()
        k = int(inputs.get("k", params["k"]))
        new_crews = int(inputs.get("new_crews", params["new_crews"]))
        if mode != "redesign" and not 1 <= k <= 10:
            raise ProcessError("invalid_number", {"field": "k"})
        if not 1 <= new_crews <= 50:
            raise ProcessError("invalid_number", {"field": "new_crews"})
    except (TypeError, ValueError):
        raise ProcessError("invalid_number", {"field": "k"})

    def work(state, s, crews):
        try:
            out = RC.recommend(ctx.conn, state, s, service, mode, k, new_crews, crews, report=ctx.report)
            ctx.report(0.6)
            out = RC.with_spots(ctx.conn, state, s, out, crews)
            ctx.report(0.8)
            return {"scenario": s.to_json(), **RC.explain(ctx.conn, state, s, out, crews)}
        except RC.RecommendError as e:
            raise ProcessError(e.code, e.params)
    return _cached_run("recommend", inputs, ctx, work,
                       f":recommend={service}/{mode}/{k}/{new_crews}")


EXPORT_FORMATS = {"pdf": ("application/pdf", "pdf"), "csv": ("text/csv; charset=utf-8", "csv"),
                  "gpkg": ("application/geopackage+sqlite3", "gpkg"), "link": (None, None)}
EXPORT_CONTENT = ("scenario", "compare", "recommend")


def _from_job(conn, job_id: str, process: str) -> dict:
    from sct.errors import ApiError
    try:
        row = jobs_get(conn, job_id)
    except ApiError as e:
        raise ProcessError(e.code, e.params)
    if row["process"] != process or row["status"] != "done":
        raise ProcessError("invalid_from_job", {"id": job_id, "process": process})
    return {"data_version": row["data_version"], **row["result"]}


def jobs_get(conn, job_id):
    from sct import jobs
    return jobs.get(conn, job_id)


def _export(inputs: dict, ctx: Context) -> dict:
    """export/logic: a PDF report, a link, a CSV or a GeoPackage of what is on screen."""
    import base64
    from sct import compute, export as X, scenario as S
    from sct.data import quality
    from sct.data_status import sources
    from sct.station_settings import base_crews
    fmt, content, lang = inputs.get("format"), inputs.get("content", "scenario"), inputs.get("lang", "en")
    if fmt not in EXPORT_FORMATS:
        raise ProcessError("invalid_export_format", {"format": fmt, "allowed": sorted(EXPORT_FORMATS)})
    if content not in EXPORT_CONTENT:
        raise ProcessError("invalid_export_content", {"content": content, "allowed": list(EXPORT_CONTENT)})
    conn, v, crews = ctx.conn, ctx.data_version, base_crews(ctx.conn)

    # what is on screen
    if content == "compare":
        cmp = _from_job(conn, inputs["from_job"], "compare") if inputs.get("from_job") else _compare(inputs, ctx)
        sc, v = cmp["scenario_a"], cmp["data_version_a"]
    elif content == "recommend":
        if not inputs.get("from_job"):
            raise ProcessError("invalid_from_job", {"id": None, "process": "recommend"})
        rec = _from_job(conn, inputs["from_job"], "recommend")
        sc, v = rec["scenario"], rec["data_version"]
    else:
        sc = _scenario(inputs.get("scenario")).to_json()
    ctx.report(0.2)

    if fmt == "link":                                               # rules 3-4
        view = inputs.get("view") or {}
        return {"format": "link", "url": X.make_link(inputs.get("app_url", "http://localhost:5173/"), sc, v, view)}

    state = _state().get(conn, v)
    col = "name_bg" if lang == "bg" else "name_en"
    names = {r[0]: r[1] for r in conn.execute(f"SELECT id, {col} FROM version_district WHERE data_version = %s", (v,))}

    def run_of(scen: dict):
        s = _scenario(scen)
        try:
            r = compute.run(conn, state, s, base_crews=crews)
        except S.ScenarioError as e:
            raise ProcessError(e.code, e.params)
        return s, r, compute.kpis(conn, state, r, s)

    if fmt == "csv":                                                # rules 5-7
        data = X.csv_bytes(cmp["kpis"], lang, names, compare=True) if content == "compare" \
            else X.csv_bytes(rec["kpis"] if content == "recommend" else run_of(sc)[2], lang, names,
                             compare=content == "recommend")
    elif fmt == "gpkg":                                             # rules 8-9
        after = (rec.get("scenario_after_spots") or rec["scenario_after"]) if content == "recommend" else sc
        s, r, k = run_of(after)
        data = X.gpkg_bytes(X.run_layers(conn, state, r, s, k, rec if content == "recommend" else None))
    else:                                                           # rules 1-2
        try:
            png = base64.b64decode(inputs["map_png"], validate=True) if inputs.get("map_png") else None
        except (TypeError, ValueError):
            raise ProcessError("invalid_input", {"field": "map_png"})
        if content == "compare":
            body = {"scenario_a": cmp["scenario_a"], "scenario_b": cmp["scenario_b"], "data_version": v, "compare": cmp}
        elif content == "recommend":
            body = {"scenario": sc, "data_version": v, "kpis": run_of(rec["scenario_after"])[2], "recommendation": rec}
        else:
            body = {"scenario": sc, "data_version": v, "kpis": run_of(sc)[2]}
        data = X.pdf_bytes(content, body, lang, png, names, sources(conn).get("sources", []), quality.reports(conn, v))
    ctx.report(0.9)
    ctype, ext = EXPORT_FORMATS[fmt]
    filename = f"sct-{content}-{v}.{ext}"
    conn.execute("INSERT INTO export_file (job_id, filename, content_type, data) VALUES (%s, %s, %s, %s) "
                 "ON CONFLICT (job_id) DO UPDATE SET filename = EXCLUDED.filename, "
                 "content_type = EXCLUDED.content_type, data = EXCLUDED.data", (ctx.job_id, filename, ctype, data))
    return {"format": fmt, "content": content, "filename": filename, "content_type": ctype,
            "size_bytes": len(data), "file": f"/api/v1/jobs/{ctx.job_id}/file", "export_data_version": v}


_SCENARIO_IN = {"scenario": {"title": "scenario", "schema": {"type": "object"}, "minOccurs": 0, "maxOccurs": 1},
                "scenario_id": {"title": "scenario_id", "schema": {"type": "string"}, "minOccurs": 0, "maxOccurs": 1}}

def _inspect(inputs, ctx):
    from sct.inspect_place import inspect
    from sct.station_settings import base_crews
    from sct import scenario as S
    try:
        location = S._loc(inputs.get("location"), "location")
    except S.ScenarioError as exc:
        raise ProcessError(exc.code, exc.params)
    return plain(inspect(ctx.conn, _state().get(ctx.conn, ctx.data_version), _scenario(inputs.get("scenario")),
                         base_crews(ctx.conn),
                         location, inputs.get("station"), ctx.report))


REGISTRY: dict[str, Process] = {
    "dispatch": Process(
        run=_dispatch,
        description="Which stations send crews to each incident, with arrival times",
        inputs=_SCENARIO_IN,
        outputs={"dispatches": {"title": "dispatches", "schema": {"type": "array"}}},
    ),
    "kpis": Process(
        run=_kpis,
        description="Every KPI for the city and each district under a scenario, against a baseline",
        inputs={**_SCENARIO_IN, "baseline": {"title": "baseline", "schema": {"oneOf": [
            {"type": "string", "enum": ["empty_roads", "now", "rush_hour", "snow"]}, {"type": "object"}]},
            "minOccurs": 0, "maxOccurs": 1}},
        outputs={"kpis": {"title": "kpis", "schema": {"type": "object"}}},
    ),
    "live": Process(
        run=_live,
        description="The live twin's hourly run: now and the next 24 hours, history and alerts",
        inputs={"now": {"title": "now", "schema": {"type": "string", "format": "date-time"}, "minOccurs": 0, "maxOccurs": 1}},
        outputs={"alerts": {"title": "alerts", "schema": {"type": "array"}}},
    ),
    "additions": Process(
        run=_additions,
        description="The scenario's placed presets, buildings and roads with their access roads, gates and notices",
        inputs=_SCENARIO_IN,
        outputs={"roads": {"title": "roads", "schema": {"type": "array"}}},
    ),
    "inspect": Process(run=_inspect, description="Service times and population at a point"),
    "areas": Process(
        run=_areas,
        description="The time of every map cell for both services (nearest street time + walking)",
        inputs=_SCENARIO_IN,
        outputs={"time_s": {"title": "time_s", "schema": {"type": "object"}}},
    ),
    "population": Process(
        run=_population,
        description="Heat map of people present and residents for the scenario's time, with fixed band edges",
        inputs=_SCENARIO_IN,
        outputs={"people": {"title": "people", "schema": {"type": "object"}}},
    ),
    "recommend": Process(
        run=_recommend,
        description="The optimal places for new or moved stations of one service, with real spots and explanation",
        inputs={**_SCENARIO_IN,
                "service": {"title": "service", "schema": {"enum": ["ambulance", "fire"]}, "minOccurs": 1, "maxOccurs": 1},
                "mode": {"title": "mode", "schema": {"enum": ["add", "move", "redesign"]}, "minOccurs": 0, "maxOccurs": 1},
                "k": {"title": "k", "schema": {"type": "integer"}, "minOccurs": 0, "maxOccurs": 1},
                "new_crews": {"title": "new_crews", "schema": {"type": "integer"}, "minOccurs": 0, "maxOccurs": 1}},
        outputs={"stations": {"title": "stations", "schema": {"type": "array"}}},
    ),
    "export": Process(
        run=_export,
        description="PDF report, link, CSV or GeoPackage of a scenario, a comparison or a recommendation",
        inputs={**_SCENARIO_IN,
                "format": {"title": "format", "schema": {"enum": sorted(EXPORT_FORMATS)}, "minOccurs": 1, "maxOccurs": 1},
                "content": {"title": "content", "schema": {"enum": list(EXPORT_CONTENT)}, "minOccurs": 0, "maxOccurs": 1},
                "from_job": {"title": "from_job", "schema": {"type": "string"}, "minOccurs": 0, "maxOccurs": 1},
                "lang": {"title": "lang", "schema": {"enum": ["en", "bg"]}, "minOccurs": 0, "maxOccurs": 1},
                "map_png": {"title": "map_png", "schema": {"type": "string", "contentEncoding": "base64"},
                            "minOccurs": 0, "maxOccurs": 1},
                "view": {"title": "view", "schema": {"type": "object"}, "minOccurs": 0, "maxOccurs": 1},
                "app_url": {"title": "app_url", "schema": {"type": "string"}, "minOccurs": 0, "maxOccurs": 1},
                "a": {"title": "a (content compare)", "schema": {"type": "object"}, "minOccurs": 0, "maxOccurs": 1},
                "b": {"title": "b (content compare)", "schema": {"oneOf": [{"type": "object"}, {"const": "twin"}]},
                      "minOccurs": 0, "maxOccurs": 1}},
        outputs={"file": {"title": "file", "schema": {"type": "string"}}},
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
