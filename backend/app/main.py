from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import auth, drafts, health, metrics, preferences, replies, threads
from app.config import get_settings
from app.db.database import engine
from app.db.redis import redis_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    yield
    await engine.dispose()
    await redis_client.aclose()
    _ = settings


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="AI-Powered Gmail Reply Assistant backend API",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(threads.router)
    app.include_router(replies.router)
    app.include_router(drafts.router)
    app.include_router(preferences.router)
    app.include_router(metrics.router)
    
    app.mount("/dashboard", StaticFiles(directory="frontend", html=True), name="dashboard")

    return app


app = create_app()
