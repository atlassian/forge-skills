from __future__ import annotations

import json
import logging
import os

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, StreamingResponse
from starlette.routing import Route

from .a2a import INVALID_REQUEST, PARSE_ERROR, STREAMING_METHODS, A2AHandler, RpcError, rpc_error, rpc_result
from .auth import AuthError, FitVerifier
from .config import Settings, load_settings
from .installations import Installations
from .tasks import TaskStore

log = logging.getLogger("agent")


def create_app(settings: Settings | None = None) -> Starlette:
    settings = settings or load_settings()
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s %(message)s")
    if settings.auth_mode == "none":
        log.warning("AUTH_MODE=none: requests are NOT authenticated. Use only for local tests.")
    verifier = FitVerifier(settings)
    installations = Installations(settings.data_dir)
    handler = A2AHandler(settings, TaskStore(), installations)

    async def authenticate(request: Request):
        try:
            return await run_in_threadpool(verifier.verify, request.headers)
        except AuthError as exc:
            log.warning("rejected %s %s: %s", request.method, request.url.path, exc)
            return None

    async def a2a_endpoint(request: Request):
        inv = await authenticate(request)
        if inv is None:
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        try:
            body = json.loads(await request.body())
        except json.JSONDecodeError:
            return JSONResponse(rpc_error(None, RpcError(PARSE_ERROR, "Parse error")))
        req_id = body.get("id") if isinstance(body, dict) else None
        if not isinstance(body, dict) or body.get("jsonrpc") != "2.0" or not isinstance(body.get("method"), str):
            return JSONResponse(rpc_error(req_id, RpcError(INVALID_REQUEST, "Invalid Request")))
        method, params = body["method"], body.get("params") or {}
        log.info("rpc %s id=%s %s", method, req_id, inv.log_fields())
        try:
            if method in STREAMING_METHODS:
                task, queue = handler.open_stream(method, params, inv)
                return StreamingResponse(handler.stream(req_id, task, queue), media_type="text/event-stream",
                                         headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
            return JSONResponse(rpc_result(req_id, await handler.call(method, params, inv)))
        except RpcError as err:
            return JSONResponse(rpc_error(req_id, err))

    async def lifecycle_endpoint(request: Request):
        inv = await authenticate(request)
        if inv is None:
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        event = await request.json()
        rec = installations.record_event(event)
        log.info("lifecycle %s cloudId=%s installationId=%s", event.get("eventType"), rec.get("cloudId"), rec.get("installationId"))
        return JSONResponse({"ok": True})

    async def healthz(_: Request):
        return JSONResponse({"ok": True, "authMode": settings.auth_mode})

    routes = [
        Route("/a2a/json-rpc", a2a_endpoint, methods=["POST"]),
        Route("/atlassian/lifecycle", lifecycle_endpoint, methods=["POST"]),
        Route("/healthz", healthz, methods=["GET"]),
    ]
    try:  # present once the build stage (scripts/build_stage.py) has been applied
        from . import config_api
    except ImportError:
        config_api = None
    if config_api is not None:
        routes += config_api.routes(settings, authenticate, installations)
    return Starlette(routes=routes)


def run() -> None:
    import uvicorn

    settings = load_settings()
    # Unauthenticated mode listens on loopback only, so nobody on the LAN can act as Jira during local tests.
    host = "127.0.0.1" if settings.auth_mode == "none" else "0.0.0.0"
    uvicorn.run(create_app(settings), host=host, port=settings.port, proxy_headers=True)


if __name__ == "__main__":
    run()
