import logging
import re
from pathlib import Path
from secrets import token_urlsafe
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.agent.gemini_client import GeminiClient
from app.api import agent_runs, chat, conversations, health, products, wishlist
from app.config import Settings
from app.database.connection import database
from app.database.repository import CatalogError
from app.services.chat_service import ChatService
from app.utils.logger import log

BASE = Path(__file__).parent
COOKIE = "smartbuy_session"


def create_app(settings: Settings | None = None, gateway=None) -> FastAPI:
    settings = settings or Settings()
    logging.basicConfig(level=settings.log_level)
    logging.getLogger("smartbuy").setLevel(settings.log_level)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    app = FastAPI(title="SmartBuy AI", version="1.0.0")
    app.state.settings = settings
    app.state.sessions = database(settings.database_url)
    app.state.chat = ChatService(app.state.sessions, settings, gateway or GeminiClient(settings))
    app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
    templates = Jinja2Templates(directory=BASE / "templates")

    @app.middleware("http")
    async def identify(request: Request, call_next):
        cookie = request.cookies.get(COOKIE, "")
        valid = re.fullmatch(r"[A-Za-z0-9_-]{43}", cookie)
        request.state.session_id = cookie if valid else token_urlsafe(32)
        request.state.request_id = uuid4().hex
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        if not valid and not request.url.path.startswith("/static/"):
            response.set_cookie(COOKIE, request.state.session_id, httponly=True, samesite="lax",
                                secure=request.url.scheme == "https", max_age=60 * 60 * 24 * 30)
        return response

    @app.exception_handler(CatalogError)
    async def unavailable(_request, error):
        return JSONResponse({"detail": str(error)}, status_code=404)

    @app.exception_handler(ValidationError)
    async def invalid_parameters(_request, _error):
        return JSONResponse({"detail": "Invalid request parameters."}, status_code=422)

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request, error):
        log("database_error", request_id=request.state.request_id, error_type=type(error).__name__)
        return JSONResponse({"detail": "The database is temporarily unavailable."}, status_code=503)

    @app.get("/", include_in_schema=False)
    def dashboard(request: Request):
        return templates.TemplateResponse(request=request, name="index.html")

    for module in (chat, conversations, products, wishlist, agent_runs, health):
        app.include_router(module.router)
    return app


app = create_app()
