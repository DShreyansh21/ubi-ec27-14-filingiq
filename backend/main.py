import logging
import os
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from backend import errors
from backend.db import get_connection
from backend.logging_config import request_id_var, setup_logging
from backend.routers import agent, analytics, auth, chat, notes
from backend.schemas import DbHealthOut, HealthOut, MessageOut

setup_logging()
logger = logging.getLogger("filingiq")

DEFAULT_ORIGINS = "http://localhost:5173,http://localhost:8080"  # Vite dev server, Docker frontend

app = FastAPI(
    title="FilingIQ API",
    description="Backend API for FilingIQ: SEC filings, ratios, RAG and peer notes",
    version="1.0.0",
    responses=errors.ERROR_RESPONSES,
)

app.include_router(auth.router)
app.include_router(notes.router)
app.include_router(analytics.router)
app.include_router(chat.router)
app.include_router(agent.router)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
    request_id_var.set(request_id)
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception as exc:
        # Handled here (not outside the CORS layer), so the browser can read the error.
        response = await errors.unexpected_error(request, exc)
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "request",
        extra={
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "duration_ms": round((time.perf_counter() - start) * 1000, 1),
        },
    )
    return response


# Added last, so it is the outer layer and error responses also get CORS headers.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        o.strip() for o in os.getenv("CORS_ORIGINS", DEFAULT_ORIGINS).split(",") if o.strip()
    ],
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID", "Content-Disposition"],
)


errors.register(app)


@app.get("/", response_model=MessageOut, tags=["system"])
def root():
    return {"message": "FilingIQ API is running"}


@app.get("/health", response_model=HealthOut, tags=["system"])
def health_check():
    return {"status": "healthy"}


@app.get("/db-health", response_model=DbHealthOut, tags=["system"])
def db_health():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            return {"database": "ok"}
