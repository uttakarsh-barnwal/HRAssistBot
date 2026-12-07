from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.auth.router import router as auth_router
from app.db.connection import init_and_seed_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_and_seed_db()
    yield


app = FastAPI(title="Acme Software HR Assistant", lifespan=lifespan)
app.include_router(auth_router)
