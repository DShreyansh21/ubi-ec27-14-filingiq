from fastapi import FastAPI

from backend.db import get_connection

app = FastAPI(
    title="FILINGIQ API",
    description="Backend API for FILINGIQ",
    version="1.0.0"
)

@app.get("/")
def root():
    return {
        "message": "FILINGIQ API is running successfully!"
    }

@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }

@app.get("/hello/{name}")
def hello(name: str):
    return {"message": f"Hello, {name}"}

@app.get("/db-health")
def db_health():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            return {"database": "ok", "result": cur.fetchone()[0]}

@app.get("/notes")
def list_notes():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, text FROM notes ORDER BY id")
            rows = cur.fetchall()
    return [{"id": r[0], "text": r[1]} for r in rows]
