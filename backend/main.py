from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import router
from app.config.settings import settings
from app.database.seed import seed_defaults
from app.database.session import Base, SessionLocal, engine
from app.storage.minio_store import store


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    store.ensure_bucket()
    db = SessionLocal()
    seed_defaults(db)
    db.close()
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation(_: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"code": 422, "message": "请求参数错误", "data": None, "request_id": None},
    )


@app.exception_handler(HTTPException)
async def http_error(_: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.status_code, "message": str(exc.detail), "data": None, "request_id": None},
    )


@app.exception_handler(Exception)
async def errors(_: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "code": 500,
            "message": str(exc) if settings.debug else "Internal server error",
            "data": None,
            "request_id": None,
        },
    )


app.include_router(router, prefix="/api/v1")
