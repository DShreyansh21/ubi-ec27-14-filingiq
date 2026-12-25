import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from backend.db import get_connection
from backend.logging_config import request_id_var, setup_logging
from backend.routers import analytics, auth, chat, notes

setup_logging()
logger = logging.getLogger("filingiq")

app = FastAPI(
    title="FilingIQ API",
    description="Backend API for FilingIQ: SEC filings, ratios, RAG and peer notes",
    version="1.0.0",
)

app.include_router(auth.router)
app.include_router(notes.router)
app.include_router(analytics.router)
app.include_router(chat.router)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
    request_id_var.set(request_id)
    start = time.perf_counter()
    response = await call_next(request)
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


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception):
    logger.exception("unhandled error")
    request_id = request_id_var.get()
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "request_id": request_id},
        headers={"X-Request-ID": request_id},
    )


@app.get("/")
def root():
    return {"message": "FilingIQ API is running"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/db-health")
def db_health():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            return {"database": "ok", "result": cur.fetchone()[0]}