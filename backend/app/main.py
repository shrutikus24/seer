from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import github, health, review

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="SEER - AI Code Review and Verification Engine",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/api")
app.include_router(github.router, prefix="/api/github")
app.include_router(review.router, prefix="/api/review")


@app.get("/")
async def root():
    return {
        "message": "Welcome to SEER API",
        "docs": "/docs",
    }
