from fastapi import APIRouter, Request, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.dependencies import DB
from app.schemas.chat import Health

router = APIRouter(tags=["health"])


@router.get("/health", response_model=Health, response_model_exclude_none=True)
def health():
    return Health(status="ok")


@router.get("/ready", response_model=Health)
def ready(request: Request, response: Response, session: DB):
    settings = request.app.state.settings
    try:
        session.execute(text("SELECT 1 FROM products LIMIT 1"))
        available = True
    except SQLAlchemyError:
        available = False
    configured = bool(settings.api_key)
    if not (available and configured):
        response.status_code = 503
    return Health(status="ready" if available and configured else "not_ready",
                  database=available, gemini_configured=configured, model=settings.gemini_model)
