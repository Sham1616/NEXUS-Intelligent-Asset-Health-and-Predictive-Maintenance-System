from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api import api_router
from app.core.config import get_settings
from app.core.exceptions import NexusError
from app.database.session import engine
from app.ml.predictor import ModelUnavailableError, ml_predictor

logger = logging.getLogger("nexus")
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        ml_predictor.load_bundle()
        logger.info("ML model bundle loaded successfully.")
    except ModelUnavailableError as exc:
        logger.warning("ML model bundle not loaded at startup: %s", exc.message)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Enterprise AI-Powered Asset Health Monitoring, Predictive Maintenance, "
        "Explainable ML, Alerting, and Work Order Management Platform."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(NexusError)
async def nexus_error_handler(_request: Request, exc: NexusError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.error_code,
                "message": exc.message,
                "details": exc.details,
            }
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": {
                "code": "REQUEST_VALIDATION_ERROR",
                "message": "Request validation failed.",
                "details": {"errors": exc.errors()},
            }
        },
    )


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_error_handler(_request: Request, exc: SQLAlchemyError) -> JSONResponse:
    logger.exception("Database error occurred: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "error": {
                "code": "DATABASE_ERROR",
                "message": "A database operation failed or the database is temporarily unavailable.",
                "details": {},
            }
        },
    )


@app.get("/health", tags=["System"])
@app.get("/api/health", tags=["System"])
def health_check() -> dict:
    db_ok = False
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    ml_ok = False
    try:
        ml_predictor.load_bundle()
        ml_ok = True
    except Exception:
        ml_ok = False

    return {
        "status": "healthy" if db_ok else "degraded",
        "database": "connected" if db_ok else "disconnected",
        "ml_model": "loaded" if ml_ok else "unavailable",
        "version": settings.APP_VERSION,
    }


app.include_router(api_router, prefix=settings.API_V1_PREFIX)
