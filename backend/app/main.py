from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text

from app.ai.providers import get_ai_status
from app.api.v1 import auth, learning, library, n4_kanji, sensei
from app.core.config import get_settings
from app.core.database import engine
from app.core.logging import logger
from app.core.rate_limit import limiter


settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Kotoba AI — Intelligent Japanese Language Learning Platform grounded in GENKI I Third Edition.",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})


@app.get("/health", tags=["Health"])
def health_check():
    db_status = "not_configured"
    if engine is not None:
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                db_status = "connected"
        except Exception as exc:
            logger.error("DB healthcheck failed: %s", exc)
            db_status = "error"
    return {
        "status": "ok" if db_status == "connected" else "degraded",
        "app": settings.APP_NAME,
        "database": db_status,
        "ai": get_ai_status(),
    }


app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(library.router, prefix=settings.API_V1_PREFIX)
app.include_router(learning.router, prefix=settings.API_V1_PREFIX)
app.include_router(sensei.router, prefix=settings.API_V1_PREFIX)
app.include_router(n4_kanji.router, prefix=settings.API_V1_PREFIX)
