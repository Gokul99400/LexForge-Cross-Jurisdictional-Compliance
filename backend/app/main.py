import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api import admin, auth, chat, legal_corpus, users
from app.config import get_settings
from app.core.exceptions import AccountStatusError, BadRequestError, EmailDeliveryError
from app.database.session import SessionLocal

settings = get_settings()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

app = FastAPI(
    title=settings.APP_NAME,
    version="0.2.0",
    description="LexForge Cross-Jurisdictional Regulatory Conflict Resolver API",
    docs_url="/api/docs" if not settings.is_production else None,
    redoc_url="/api/redoc" if not settings.is_production else None,
)


@app.exception_handler(AccountStatusError)
async def account_status_exception_handler(_request: Request, exc: AccountStatusError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "code": exc.error_code},
    )


@app.exception_handler(BadRequestError)
async def bad_request_exception_handler(_request: Request, exc: BadRequestError):
    payload: dict[str, str] = {"detail": exc.detail}
    if exc.error_code:
        payload["code"] = exc.error_code
    return JSONResponse(status_code=exc.status_code, content=payload)


@app.exception_handler(EmailDeliveryError)
async def email_delivery_exception_handler(_request: Request, exc: EmailDeliveryError):
    payload = {"detail": exc.detail, "code": exc.error_code, **exc.extra}
    return JSONResponse(status_code=exc.status_code, content=payload)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", settings.CSRF_HEADER_NAME],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    if (
        request.url.path.startswith("/api/auth")
        or request.url.path.startswith("/api/admin")
        or request.url.path.startswith("/api/chat")
        or request.url.path.startswith("/api/legal-corpus")
    ):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
    return response


@app.get("/api/health", tags=["Health"])
def health_check() -> dict[str, str]:
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logging.getLogger(__name__).error("Health check failed: PostgreSQL is unavailable.")
        raise HTTPException(status_code=503, detail="Service temporarily unavailable.") from None
    return {"status": "ok", "service": "lexforge-api", "database": "ok"}


app.include_router(auth.router)
app.include_router(users.router)
app.include_router(admin.router)
app.include_router(chat.router)
app.include_router(legal_corpus.router)
