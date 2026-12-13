"""API service: everything under /api/v1 (core/api/conventions).

pygeoapi serves collections and the process list; process execution and
jobs go to the job table so they report status and progress in the form of
conventions rule 5. Every error leaves as {code, message_key, params}.
"""
import json
import re

import psycopg
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Mount, Route

from sct import data_status, district_space, jobs, scenarios_store, station_settings
from sct.errors import ApiError, error_body
from sct.heartbeat import db_ok
from sct.settings import database_url


def _conn():
    return psycopg.connect(database_url())


async def health(request):
    ok = db_ok()
    return JSONResponse({"status": "ok" if ok else "db_unreachable"}, status_code=200 if ok else 503)


async def execute(request: Request):
    try:
        body = await request.json()
    except json.JSONDecodeError:
        raise ApiError(400, "invalid_json")
    if not isinstance(body, dict):
        raise ApiError(400, "invalid_json")
    inputs = body.get("inputs", body)
    with _conn() as conn:
        out = jobs.submit(conn, request.path_params["process_id"], inputs,
                          body.get("viewer"), body.get("revision", 0))
    return JSONResponse(out, status_code=201, headers={"Location": f"/api/v1/jobs/{out['job_id']}"})


async def _json(request: Request) -> dict:
    try:
        body = await request.json()
    except json.JSONDecodeError:
        raise ApiError(400, "invalid_json")
    if not isinstance(body, dict):
        raise ApiError(400, "invalid_json")
    return body


async def scenarios(request: Request):
    with _conn() as conn:
        if request.method == "POST":
            return JSONResponse(scenarios_store.save(conn, await _json(request)), status_code=201)
        return JSONResponse({"scenarios": scenarios_store.list_all(conn)})


async def scenario_item(request: Request):
    sid = request.path_params["scenario_id"]
    with _conn() as conn:
        if request.method == "DELETE":
            scenarios_store.delete(conn, sid)
            return Response(status_code=204)
        if request.method == "PATCH":
            return JSONResponse(scenarios_store.update(conn, sid, await _json(request)))
        return JSONResponse(scenarios_store.get(conn, sid))


async def data_status_route(request: Request):
    with _conn() as conn:
        return JSONResponse({"groups": data_status.status(conn)})


async def data_sources_route(request: Request):
    with _conn() as conn:
        return JSONResponse(data_status.sources(conn))


async def model_route(request: Request):
    from sct.model_settings import update
    patch = await _json(request) if request.method == "PUT" else None
    with _conn() as conn:
        return JSONResponse(update(conn, patch))


async def hospitals_route(request: Request):
    from sct.data.hospitals import collection
    with _conn() as conn:
        return JSONResponse(collection(conn))


async def stations_route(request: Request):
    with _conn() as conn:
        return JSONResponse(station_settings.stations(conn))


async def station_crews_route(request: Request):
    body = await _json(request)
    if "crews_total" not in body:
        raise ApiError(400, "invalid_crews", {"field": "crews_total", "max": station_settings.MAX_CREWS})
    with _conn() as conn:
        return JSONResponse(station_settings.set_crews(conn, request.path_params["station_id"], body["crews_total"]))


async def district_space_route(request: Request):
    body = await _json(request)
    with _conn() as conn:
        return JSONResponse(district_space.built_share(conn, body.get("ring")))


async def job_status(request: Request):
    with _conn() as conn:
        return JSONResponse(jobs.status(conn, request.path_params["job_id"]))


async def job_result(request: Request):
    with _conn() as conn:
        return JSONResponse(jobs.result(conn, request.path_params["job_id"]))


async def live_route(request: Request):
    """live/logic: the headline KPI for the past and next 24 hours and the current alerts."""
    from datetime import datetime
    from sct import live, scenario as S
    service = request.query_params.get("service")
    if service is not None and service not in live.SERVICES:
        raise ApiError(400, "invalid_service", {"service": service})
    with _conn() as conn:
        return JSONResponse(live.view(conn, datetime.now(S.SOFIA), service))


async def job_file(request: Request):
    """The file an export job made (export/logic)."""
    job_id = request.path_params["job_id"]
    with _conn() as conn:
        jobs.result(conn, job_id)               # not done or failed: the error format
        row = conn.execute("SELECT filename, content_type, data FROM export_file WHERE job_id = %s",
                           (job_id,)).fetchone()
    if row is None:
        raise ApiError(404, "file_not_found", {"id": job_id})
    return Response(bytes(row[2]), media_type=row[1],
                    headers={"Content-Disposition": f'attachment; filename="{row[0]}"'})


def _snake(code: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", code).lower().replace("-", "_")


class ErrorFormat(BaseHTTPMiddleware):
    """Turn pygeoapi's OGC exceptions ({code, description}) into our format."""

    async def dispatch(self, request, call_next):
        response = await call_next(request)
        if response.status_code < 400:
            return response
        raw = b"".join([chunk async for chunk in response.body_iterator])
        try:
            data = json.loads(raw)
        except ValueError:
            data = None
        if isinstance(data, dict) and {"code", "message_key", "params"} <= data.keys():
            body = data
        else:
            code = _snake(data.get("code", "")) if isinstance(data, dict) else ""
            fallback = {404: "not_found", 405: "method_not_allowed"}.get(response.status_code, f"http_{response.status_code}")
            body = error_body(code or fallback)
        headers = {k: v for k, v in response.headers.items() if k.lower() not in ("content-length", "content-type")}
        return JSONResponse(body, status_code=response.status_code, headers=headers)


async def api_error(request, exc: ApiError):
    return JSONResponse(exc.body(), status_code=exc.status)


async def http_error(request, exc: HTTPException):
    code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, f"http_{exc.status_code}")
    return JSONResponse(error_body(code), status_code=exc.status_code)


async def server_error(request, exc: Exception):
    return JSONResponse(error_body("internal_error"), status_code=500)


def _pygeoapi():
    from pygeoapi.starlette_app import APP  # reads PYGEOAPI_CONFIG / PYGEOAPI_OPENAPI
    return APP


routes = [
    Route("/api/v1/health", health),
    Route("/api/v1/processes/{process_id}/execution", execute, methods=["POST"]),
    Route("/api/v1/data-status", data_status_route),
    Route("/api/v1/data-sources", data_sources_route),
    Route("/api/v1/settings/model", model_route, methods=["GET", "PUT"]),
    Route("/api/v1/hospitals", hospitals_route),
    Route("/api/v1/stations", stations_route),
    Route("/api/v1/district-space", district_space_route, methods=["POST"]),
    Route("/api/v1/settings/crews/{station_id}", station_crews_route, methods=["PUT"]),
    Route("/api/v1/scenarios", scenarios, methods=["GET", "POST"]),
    Route("/api/v1/scenarios/{scenario_id}", scenario_item, methods=["GET", "PATCH", "DELETE"]),
    Route("/api/v1/jobs/{job_id}", job_status),
    Route("/api/v1/jobs/{job_id}/results", job_result),
    Route("/api/v1/jobs/{job_id}/file", job_file),
    Route("/api/v1/live", live_route),
    Mount("/api/v1", app=_pygeoapi()),
]

app = Starlette(
    routes=routes,
    middleware=[Middleware(ErrorFormat)],
    exception_handlers={ApiError: api_error, HTTPException: http_error, Exception: server_error},
)
