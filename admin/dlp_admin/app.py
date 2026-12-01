# SPDX-License-Identifier: AGPL-3.0-or-later
"""Console d'administration : analyse visuelle des événements de sécurité.

Service optionnel. Il lit le journal d'événements de la passerelle (métadonnées seulement,
jamais de contenu) et l'affiche sous forme de tableau de bord.

Lancement :  uvicorn dlp_admin.app:create_app --factory --port 8070
Variables d'environnement :
  DLP_EVENTS_FILE     journal à analyser (obligatoire)
  DLP_ADMIN_USER      identifiant (défaut : admin)
  DLP_ADMIN_PASSWORD  mot de passe (obligatoire : le service refuse de démarrer sans)
  DLP_DISCOVERY_FILE  résultat du repérage des outils d'IA (défaut : discovery.json à côté du journal)
"""

from __future__ import annotations

import json
import os
import secrets
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from . import __version__
from .analytics import PERIODS, SILENT_AFTER_MIN, Filters, devices_report, recent, summarize
from .store import EventStore

STATIC_DIR = Path(__file__).parent / "static"
STATIC_FILES = {"app.js": "text/javascript", "app.css": "text/css"}
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
}


def create_app(events_file: str | None = None, user: str | None = None, password: str | None = None) -> FastAPI:
    events_file = events_file or os.getenv("DLP_EVENTS_FILE", "")
    user = user or os.getenv("DLP_ADMIN_USER", "admin")
    password = password if password is not None else os.getenv("DLP_ADMIN_PASSWORD", "")
    if not events_file:
        raise RuntimeError("DLP_EVENTS_FILE n'est pas défini : indiquez le journal d'événements à analyser.")
    if not password:
        raise RuntimeError("DLP_ADMIN_PASSWORD n'est pas défini : la console refuse de démarrer sans mot de passe.")

    store = EventStore(events_file)
    security = HTTPBasic(realm="Console DaLoP IA")

    def authenticated(credentials: HTTPBasicCredentials = Depends(security)) -> str:
        ok_user = secrets.compare_digest(credentials.username.encode(), user.encode())
        ok_pass = secrets.compare_digest(credentials.password.encode(), password.encode())
        if not (ok_user and ok_pass):
            raise HTTPException(401, "Identifiants incorrects", headers={"WWW-Authenticate": 'Basic realm="Console DaLoP IA"'})
        return credentials.username

    app = FastAPI(title="Console DaLoP IA", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "service": "admin"}

    @app.get("/", dependencies=[Depends(authenticated)])
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html; charset=utf-8")

    @app.get("/static/{name}", dependencies=[Depends(authenticated)])
    def static(name: str) -> FileResponse:
        if name not in STATIC_FILES:
            raise HTTPException(404)
        return FileResponse(STATIC_DIR / name, media_type=f"{STATIC_FILES[name]}; charset=utf-8")

    def filters(
        period: str = Query("7d"),
        provider: str | None = None,
        app_name: str | None = Query(None, alias="app"),
        action: str | None = None,
        tz: int = Query(0, ge=-840, le=840),
    ) -> Filters:
        if period not in PERIODS:
            raise HTTPException(422, f"période inconnue : {period}")
        return Filters(period=period, provider=provider or None, app=app_name or None, action=action or None,
                       tz_minutes=tz)

    @app.get("/api/summary", dependencies=[Depends(authenticated)])
    def api_summary(f: Filters = Depends(filters)) -> JSONResponse:
        data = summarize(store.events(), f)
        data["source"] = {"file": str(store.path), "exists": store.path.exists(),
                          "invalid_lines": store.invalid_lines}
        return JSONResponse(data)

    @app.get("/api/discovery", dependencies=[Depends(authenticated)])
    def api_discovery() -> JSONResponse:
        """Résultat du dernier repérage des outils d'IA (python -m dlp_admin.discovery)."""
        path = Path(os.getenv("DLP_DISCOVERY_FILE") or Path(store.path).with_name("discovery.json"))
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return JSONResponse({"available": False, "file": str(path)})
        except (OSError, ValueError):
            return JSONResponse({"available": False, "file": str(path), "error": "fichier illisible"})
        return JSONResponse({"available": True, "file": str(path), **data})

    @app.get("/api/devices", dependencies=[Depends(authenticated)])
    def api_devices(silent_after_min: int = Query(SILENT_AFTER_MIN, ge=5, le=1440)) -> JSONResponse:
        return JSONResponse(devices_report(store.devices(), silent_after_min))

    @app.get("/api/events", dependencies=[Depends(authenticated)])
    def api_events(f: Filters = Depends(filters), limit: int = Query(50, ge=1, le=500)) -> JSONResponse:
        return JSONResponse(recent(store.events(), f, limit))

    return app
