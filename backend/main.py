from fastapi import FastAPI

from backend.db import get_connection

from backend.routers import analytics, auth, notes



app = FastAPI(
    title="FilingIQ API",
    description="Backend API for FilingIQ: SEC filings, ratios, RAG and peer notes",
    version="1.0.0",
)
app.include_router(auth.router)
app.include_router(notes.router)
app.include_router(analytics.router)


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