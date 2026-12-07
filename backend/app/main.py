from contextlib import asynccontextmanager
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.auth.router import router as auth_router
from app.chat.router import router as chat_router
from app.db.connection import init_and_seed_db
from app.logging_config import log_unhandled_error
from app.schemas import ChatResponse, ErrorDetail


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_and_seed_db()
    yield


app = FastAPI(title="Acme Software HR Assistant", lifespan=lifespan)


@app.middleware("http")
async def attach_request_id(request: Request, call_next):
    request.state.request_id = str(uuid.uuid4())
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, _exc: RequestValidationError):
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    if request.url.path == "/chat":
        payload = ChatResponse(
            request_id=request_id,
            message="Please enter a valid message (1 to 500 characters).",
            widget=None,
            error=ErrorDetail(
                code="VALIDATION_ERROR",
                message="Invalid request payload.",
                retryable=False,
            ),
        )
        return JSONResponse(status_code=422, content=payload.model_dump())
    return JSONResponse(status_code=422, content={"detail": "Invalid request payload."})


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    log_unhandled_error(request_id=request_id, exc_type=type(exc).__name__)
    payload = ChatResponse(
        request_id=request_id,
        message="Something went wrong. Please try again.",
        widget=None,
        error=ErrorDetail(
            code="INTERNAL_ERROR",
            message="An unexpected error occurred.",
            retryable=True,
        ),
    )
    return JSONResponse(status_code=500, content=payload.model_dump())


app.include_router(auth_router)
app.include_router(chat_router)
