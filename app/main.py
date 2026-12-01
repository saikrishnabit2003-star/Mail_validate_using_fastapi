from fastapi import FastAPI
from app.api.routes import router

app=FastAPI(
    title="Email Validation API",
    description="FastAPI backend for email validation",
    version="1.0.0",
)

app.include_router(router)

@app.get("/")
def root():
    return {
        "message": "Email Validation API is running"
    }

@app.get("/health")
def health():
    return {"status":"healthy"}