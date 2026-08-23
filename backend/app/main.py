from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.v1.portfolios import router as portfolios_router
from app.api.v1.risk import router as risk_router
from app.core.config import Settings
from app.core.errors import ApiError
from app.data.providers.base import MarketDataProvider
from app.data.providers.yahoo import YahooMarketDataProvider
from app.db.database import Database


def _error_body(request: Request, code: str, message: str, details: Any = None) -> dict:
    return {
        "code": code,
        "message": message,
        "details": details,
        "requestId": request.state.request_id,
    }


def create_app(
    database_url: str | None = None,
    market_data_provider: MarketDataProvider | None = None,
) -> FastAPI:
    settings = Settings()
    database = Database(database_url or settings.database_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        database.create_schema()
        yield
        database.dispose()

    application = FastAPI(title=settings.app_name, version="0.2.0", lifespan=lifespan)
    application.state.database = database
    application.state.market_data_provider = market_data_provider or YahooMarketDataProvider()
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def request_context(request: Request, call_next):
        request.state.request_id = request.headers.get("X-Request-ID", str(uuid4()))
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @application.exception_handler(ApiError)
    async def api_error_handler(request: Request, error: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=error.status_code,
            content=_error_body(request, error.code, error.message, error.details),
        )

    @application.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        errors = error.errors()
        message = errors[0]["msg"] if errors else "Request validation failed"
        serializable_errors = [
            {key: value for key, value in item.items() if key != "ctx"} for item in errors
        ]
        return JSONResponse(
            status_code=422,
            content=_error_body(request, "validation_error", message, serializable_errors),
        )

    @application.get("/health/live", tags=["health"])
    def liveness() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/health/ready", tags=["health"])
    def readiness() -> dict[str, str]:
        with database.session_factory() as session:
            session.execute(text("SELECT 1"))
        return {"status": "ready", "database": "ok"}

    application.include_router(portfolios_router, prefix="/api/v1")
    application.include_router(risk_router, prefix="/api/v1")
    return application


app = create_app()
