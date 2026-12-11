from fastapi import FastAPI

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