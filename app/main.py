"""
Flight Monitor – API principal FastAPI.

Iniciar:
    uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse

from app.api import api_router
from app.api.pages import router as pages_router
from app.config import get_settings
from app.database import close_db, init_db

settings = get_settings()

# ── Logging ─────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.DEBUG if settings.APP_DEBUG else logging.INFO,
    format="%(asctime)s │ %(levelname)-8s │ %(name)s │ %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("flight_monitor")


# ── Lifespan ────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 Iniciando Travel Deal Agent API...")
    await init_db()

    # Semeia a configuração padrão do agente (idempotente).
    try:
        from app.database import get_session_ctx
        from app.services.config_service import seed_inicial

        async with get_session_ctx() as session:
            await seed_inicial(session)
    except Exception as exc:  # não derruba a app se o seed falhar
        logger.warning("Seed inicial da configuração não executado: %s", exc)

    yield
    logger.info("🛑 Encerrando Travel Deal Agent API...")
    await close_db()


# ── App ─────────────────────────────────────────────────────────────
app = FastAPI(
    title="✈️ Flight Monitor Brasil",
    description=(
        "API para monitoramento de passagens aéreas no Brasil. "
        "Busca promoções em Google Flights, Decolar e outros, "
        "com notificações via Telegram e WhatsApp."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS – permitir frontend acessar
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Em produção, restringir
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ─────────────────────────────────────────────────────────
app.include_router(api_router, prefix="/api/v1")
app.include_router(pages_router)


# ── Health check ────────────────────────────────────────────────────
@app.get("/health", tags=["Sistema"])
async def health():
    return {"status": "ok", "service": "flight_monitor"}


@app.get("/", tags=["Sistema"])
async def root():
    return RedirectResponse("/login", status_code=302)


# ── Error handlers ──────────────────────────────────────────────────
from fastapi.exceptions import HTTPException as FastAPIHTTPException


@app.exception_handler(FastAPIHTTPException)
async def http_exception_handler(request: Request, exc: FastAPIHTTPException):
    # Redirect to login for 401 on page requests (non-API)
    if exc.status_code == 401 and not request.url.path.startswith("/api/"):
        return RedirectResponse("/login", status_code=302)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Erro não tratado: %s", exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Erro interno do servidor. Tente novamente."},
    )
