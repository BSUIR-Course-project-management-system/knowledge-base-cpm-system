import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api import cache, groups, schedule, service, topics
from app.composition import build_storage
from app.core.exceptions import (
    CacheNotReadyError,
    RefreshInProgressError,
    SheetsAuthorizationError,
)
from app.core.logging import setup_logging
from app.settings import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()
setup_logging(settings.log_level)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    try:
        storage = build_storage(settings)
    except SheetsAuthorizationError:
        logger.exception("Не удалось авторизоваться в Google API")
        raise

    app.state.storage = storage
    app.state.refresh_task = None

    if (
        settings.refresh_on_startup
        and not settings.use_stub_storage
        and storage.refresh_status().status == "started"
    ):
        storage.try_start_refresh()
        app.state.refresh_task = asyncio.create_task(
            asyncio.to_thread(storage.run_refresh)
        )
        logger.info("Запущено фоновое обновление данных при старте")

    try:
        yield
    finally:
        task = app.state.refresh_task
        if task is not None:
            results = await asyncio.gather(task, return_exceptions=True)
            for result in results:
                if isinstance(result, BaseException):
                    logger.error(
                        "Фоновое обновление завершилось ошибкой: %s", result
                    )


app = FastAPI(title="Data Storage Service", lifespan=lifespan)


@app.exception_handler(CacheNotReadyError)
async def cache_not_ready(request: Request, exc: CacheNotReadyError):
    return JSONResponse(status_code=503, content={"detail": "Кэш ещё не загружен"})


@app.exception_handler(RefreshInProgressError)
async def refresh_busy(request: Request, exc: RefreshInProgressError):
    return JSONResponse(status_code=409, content={"detail": "Обновление уже идёт"})


for r in (topics.router, schedule.router, groups.router, cache.router, service.router):
    app.include_router(r)
