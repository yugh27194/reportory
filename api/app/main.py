"""FastAPI 앱. 실행: `uvicorn app.main:app`."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import errors
from app.config import get_settings
from app.db import dispose_engine
from app.routers import (
    account,
    applications,
    documents,
    entries,
    evidence,
    files,
    followups,
    growth,
    imports,
    internal,
    items,
    jobs,
    me,
    proposals,
    public,
    recommendations,
)

API_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await dispose_engine()


def create_app() -> FastAPI:
    # AUTH_MODE=demo가 원격 DB와 함께 켜져 있으면 여기서 멈춘다.
    if get_settings().demo_auth:
        logging.getLogger("reportory").warning(
            "로컬 데모 모드: 로그인 없이 데모 사용자로 동작한다."
        )
    app = FastAPI(title="re:portory API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    errors.install(app)
    for module in (
        me,
        entries,
        proposals,
        followups,
        growth,
        items,
        evidence,
        imports,
        documents,
        account,
        recommendations,
        applications,
        jobs,
        public,
        internal,
        files,
    ):
        app.include_router(module.router, prefix=API_PREFIX)

    @app.get("/healthz", include_in_schema=False)
    async def healthz():
        return {"ok": True}

    return app


app = create_app()
