"""API service. pygeoapi is mounted under /api/v1 in P0-05."""
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from sct.heartbeat import db_ok


async def health(request):
    ok = db_ok()
    return JSONResponse({"status": "ok" if ok else "db_unreachable"}, status_code=200 if ok else 503)


app = Starlette(routes=[Route("/api/v1/health", health)])
