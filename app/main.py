"""Construcción de la aplicación."""
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api import router
from app.catalog import load_catalog
from app.domain import DomainError
from app.realtime import Hub
from app.service import OrderService
from app.storage import Storage

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


def create_app(db_path=None, catalog_path=None) -> FastAPI:
    db_path = db_path or os.environ.get("ENTRE_VICHES_DB") or ROOT / "data" / "entre-viches.db"
    # Sin /docs: esas páginas cargan recursos desde Internet.
    app = FastAPI(title="Entre Viches", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.catalog = load_catalog(catalog_path or ROOT / "catalog" / "cocktails.json")
    app.state.service = OrderService(Storage(db_path), app.state.catalog)
    app.state.hub = Hub()

    @app.exception_handler(DomainError)
    async def domain_error(request: Request, error: DomainError):
        return _error(error.status, error.code, error.message)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError):
        return _error(422, "invalid_request", "La petición no es válida.")

    @app.middleware("http")
    async def revalidate(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-cache"
        return response

    app.include_router(router)
    app.mount("/static", StaticFiles(directory=WEB), name="static")

    @app.get("/")
    async def home():
        return RedirectResponse("/menu")

    @app.get("/menu")
    async def menu():
        return FileResponse(WEB / "menu.html")

    @app.get("/barra")
    async def barra():
        return FileResponse(WEB / "barra.html")

    return app
