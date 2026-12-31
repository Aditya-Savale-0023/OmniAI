"""
OmniAI — FastAPI Application Entry Point
Re-architected AI Assistant with multi-agent orchestration.
"""

import os
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import settings
from database import init_db
from core.exceptions import OmniAIError

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("omniai")

# Reduce SQLAlchemy verbosity (suppress per-query SQL logs)
logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle events."""
    # --- STARTUP ---
    logger.info("🚀 OmniAI Starting...")

    # Create database tables
    await init_db()
    logger.info("✅ Database initialized")

    # Seed default "General" dashboard
    try:
        from routers.dashboard import ensure_default_dashboard
        from database import async_session
        async with async_session() as db:
            await ensure_default_dashboard(db)
        logger.info("✅ Default dashboard ensured")
    except Exception as e:
        logger.warning(f"⚠️ Default dashboard seed: {e}")

    # Create directories
    for d in ["uploads", "reports", "static/audio", "chroma_db"]:
        os.makedirs(d, exist_ok=True)

    # Try to initialize Vanna (non-blocking)
    try:
        from services.sql_service import initialize_vanna
        initialize_vanna()
        logger.info("✅ Vanna SQL agent initialized")
    except Exception as e:
        logger.warning(f"⚠️ Vanna init skipped: {e} — will retry on first query")

    # Start scheduler
    try:
        from services.scheduler_service import start_scheduler
        start_scheduler()
        logger.info("✅ APScheduler started")
    except Exception as e:
        logger.warning(f"⚠️ Scheduler init skipped: {e}")

    logger.info("✅ OmniAI ready at http://localhost:%d", settings.PORT)
    yield

    # --- SHUTDOWN ---
    logger.info("🛑 OmniAI shutting down...")
    try:
        from services.scheduler_service import stop_scheduler
        stop_scheduler()
    except Exception:
        pass


# Create FastAPI app
app = FastAPI(
    title="OmniAI",
    description="AI-powered multi-agent workspace",
    version="5.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Templates
templates = Jinja2Templates(directory="templates")


# --- Global Error Handler ---
@app.exception_handler(OmniAIError)
async def omniai_error_handler(request: Request, exc: OmniAIError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"status": "error", "error": exc.message},
    )


@app.exception_handler(Exception)
async def generic_error_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"status": "error", "error": "An internal error occurred"},
    )


# --- Include Routers ---
from routers.chat import router as chat_router
from routers.email import router as email_router
from routers.documents import router as documents_router
from routers.schedules import router as schedules_router
from routers.dashboard import router as dashboard_router
from routers.voice import router as voice_router
from routers.report import router as report_router
from routers.training import router as training_router

app.include_router(chat_router)
app.include_router(email_router)
app.include_router(documents_router)
app.include_router(schedules_router)
app.include_router(dashboard_router)
app.include_router(voice_router)
app.include_router(report_router)
app.include_router(training_router)


# --- Page Routes ---
@app.get("/")
async def chat_page(request: Request):
    return templates.TemplateResponse("chat.html", {"request": request})


@app.get("/dashboard")
async def dashboard_page(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})


@app.get("/documents")
async def documents_page(request: Request):
    return templates.TemplateResponse("documents.html", {"request": request})


@app.get("/drafts")
async def drafts_page(request: Request):
    return templates.TemplateResponse("drafts.html", {"request": request})


@app.get("/schedules")
async def schedules_page(request: Request):
    return templates.TemplateResponse("schedules.html", {"request": request})


@app.get("/training")
async def training_page(request: Request):
    return templates.TemplateResponse("training.html", {"request": request})


# --- Health Check ---
@app.get("/api/health")
async def health_check():
    return {
        "status": "ok",
        "version": "5.0.0",
        "features": {
            "chat": True,
            "sql": True,
            "email": True,
            "documents": True,
            "schedules": True,
            "voice": settings.ELEVENLABS_API_KEY is not None,
            "training": True,
        },
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=settings.PORT, reload=settings.DEBUG)
