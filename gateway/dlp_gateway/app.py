# SPDX-License-Identifier: AGPL-3.0-or-later
"""Passerelle LLM : se place entre les applications internes et les fournisseurs d'IA.

Les applications changent seulement leur URL de base :
  OpenAI    : base_url = "http://<passerelle>:8090/openai/v1"
  Anthropic : base_url = "http://<passerelle>:8090/anthropic"

Pour chaque requête : analyse du contenu, puis blocage (types interdits) ou
masquage par jetons, envoi au fournisseur, et restauration des vraies valeurs
dans la réponse, y compris en streaming.

En-têtes optionnels envoyés par l'application (jamais transmis au fournisseur) :
  X-DLP-User : identifiant de l'utilisateur final (pseudonymisé dans les événements)
  X-DLP-App  : nom de l'application appelante
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.concurrency import run_in_threadpool

from dlp_engine import Engine

from . import events
from .config import Settings
from .browser import register_browser_routes
from .transparency import register_transparency_routes
from .inspection import Inspection, inspect_request, restore_json
from .streaming import AnthropicStream, OpenAIChatStream, OpenAIResponsesStream, parse_sse

logger = logging.getLogger("dlp_gateway")

# En-têtes à ne jamais recopier tels quels.
_HOP_BY_HOP = {
    "host", "content-length", "connection", "keep-alive", "transfer-encoding", "te", "trailer",
    "upgrade", "proxy-authorization", "proxy-authenticate", "accept-encoding",
}
_RESPONSE_DROP = _HOP_BY_HOP | {"content-encoding"}
_DLP_HEADERS = {"x-dlp-user", "x-dlp-app"}


def _forward_headers(request: Request) -> dict[str, str]:
    return {
        k: v for k, v in request.headers.items()
        if k.lower() not in _HOP_BY_HOP and k.lower() not in _DLP_HEADERS
    }


def _response_headers(upstream: httpx.Response) -> dict[str, str]:
    return {k: v for k, v in upstream.headers.items() if k.lower() not in _RESPONSE_DROP}


def _blocked_response(provider: str, blocked: list[str]) -> JSONResponse:
    message = (
        "Requête bloquée par la politique de protection des données : "
        f"données interdites détectées ({', '.join(blocked)}). "
        "Retirez ces informations puis réessayez."
    )
    if provider == "anthropic":
        body = {"type": "error", "error": {"type": "permission_error", "message": message}}
    else:
        body = {"error": {"message": message, "type": "dlp_policy_violation",
                          "code": "sensitive_data_blocked", "param": None}}
    return JSONResponse(body, status_code=403, headers={"X-DLP-Action": "block"})


def _unavailable_response(provider: str) -> JSONResponse:
    message = "Le contrôle de protection des données est indisponible ; requête refusée par sécurité."
    if provider == "anthropic":
        body = {"type": "error", "error": {"type": "api_error", "message": message}}
    else:
        body = {"error": {"message": message, "type": "dlp_unavailable", "code": "dlp_unavailable", "param": None}}
    return JSONResponse(body, status_code=503)


def _stream_adapter(provider: str, path: str, session):
    if provider == "anthropic":
        return AnthropicStream(session)
    if path.startswith("responses"):
        return OpenAIResponsesStream(session)
    return OpenAIChatStream(session)


def create_app(
    settings: Settings | None = None,
    engine: Engine | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()
    events.configure(settings.events_file or None)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.http = httpx.AsyncClient(timeout=settings.upstream_timeout_s, transport=transport)
        yield
        await app.state.http.aclose()

    app = FastAPI(title="DaLoP IA — passerelle", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine or Engine()

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok", "mode": settings.mode, "block_types": sorted(settings.block_types),
                "browser": "enabled" if settings.extension_token else "disabled",
                "browser_mode": settings.browser_mode, "browser_fail_mode": settings.browser_fail_mode,
                "api_proxy": "enabled" if settings.api_proxy else "disabled"}

    # L'extension peut viser une passerelle du réseau interne (adresse imposée par stratégie de
    # groupe) : on autorise les appels venant d'une extension Chrome/Edge sur les seules routes
    # navigateur. Le jeton reste exigé ; aucun cookie n'est accepté.
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"^chrome-extension://[a-p]{32}$",
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-DLP-Extension-Token"],
        allow_credentials=False,
        max_age=600,
    )
    register_browser_routes(app, settings)
    register_transparency_routes(app, settings)

    async def proxy(provider: str, path: str, request: Request) -> Response:
        if not settings.api_proxy:
            return JSONResponse(status_code=403, content={"error": {
                "type": "dlp_api_proxy_disabled",
                "message": "Relais API désactivé sur cette instance (DLP_API_PROXY=off).",
            }})
        upstream_base = settings.anthropic_upstream if provider == "anthropic" else settings.openai_upstream
        url = f"{upstream_base}/v1/{path}"
        if request.url.query:
            url += f"?{request.url.query}"
        headers = _forward_headers(request)

        # Requêtes sans corps JSON (GET /models...) : simple relais.
        raw = await request.body()
        if request.method != "POST" or not raw:
            upstream = await app.state.http.request(request.method, url, headers=headers, content=raw)
            return Response(upstream.content, upstream.status_code, _response_headers(upstream))
        try:
            body = json.loads(raw)
        except json.JSONDecodeError:
            return Response("Corps JSON invalide", status_code=400)

        started = time.perf_counter()
        try:
            inspection: Inspection = await run_in_threadpool(inspect_request, body, app.state.engine, settings)
        except Exception:  # noqa: BLE001 - le détail part dans les journaux, pas au client
            logger.exception("échec de l'inspection")
            if settings.fail_mode != "open":
                return _unavailable_response(provider)
            inspection = Inspection(body=body, session=None, action="fail_open")  # type: ignore[arg-type]
        latency = (time.perf_counter() - started) * 1000

        events.emit(events.build_event(
            provider=provider, path=path, action=inspection.action,
            type_counts=inspection.type_counts, blocked_types=inspection.blocked_types,
            max_score=max((f.score for f in inspection.findings), default=0.0),
            user_hash=events.pseudonymize(request.headers.get("x-dlp-user"), settings.user_hash_key),
            app=request.headers.get("x-dlp-app"), latency_ms=latency,
        ))

        if inspection.action == "block":
            return _blocked_response(provider, inspection.blocked_types)

        payload = json.dumps(inspection.body, ensure_ascii=False).encode("utf-8")
        headers["content-type"] = "application/json"
        session = inspection.session
        must_restore = session is not None and bool(session.mapping)

        if isinstance(body, dict) and body.get("stream"):
            upstream_req = app.state.http.build_request("POST", url, headers=headers, content=payload)
            upstream = await app.state.http.send(upstream_req, stream=True)
            out_headers = _response_headers(upstream)
            out_headers["X-DLP-Action"] = inspection.action
            is_sse = "text/event-stream" in upstream.headers.get("content-type", "")

            async def relay() -> AsyncIterator[bytes]:
                try:
                    if not (must_restore and is_sse):
                        async for chunk in upstream.aiter_raw():
                            yield chunk
                        return
                    adapter = _stream_adapter(provider, path, session)
                    async for ev in parse_sse(upstream.aiter_lines()):
                        for out in adapter.process(ev):
                            yield out.encode()
                finally:
                    await upstream.aclose()

            return StreamingResponse(relay(), status_code=upstream.status_code, headers=out_headers)

        upstream = await app.state.http.post(url, headers=headers, content=payload)
        out_headers = _response_headers(upstream)
        out_headers["X-DLP-Action"] = inspection.action
        if must_restore and "json" in upstream.headers.get("content-type", ""):
            restored = restore_json(upstream.json(), session)
            return JSONResponse(restored, status_code=upstream.status_code, headers=out_headers)
        return Response(upstream.content, upstream.status_code, out_headers)

    @app.api_route("/openai/v1/{path:path}", methods=["GET", "POST", "DELETE"])
    async def openai_proxy(path: str, request: Request) -> Response:
        return await proxy("openai", path, request)

    @app.api_route("/anthropic/v1/{path:path}", methods=["GET", "POST"])
    async def anthropic_proxy(path: str, request: Request) -> Response:
        return await proxy("anthropic", path, request)

    return app


app = create_app()
