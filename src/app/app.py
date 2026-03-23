from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.exercises import exercises_router
from app.api.v1.sets import sets_router
from app.api.v1.users import auth_router
from app.api.v1.workouts import workouts_router
from app.models.db import create_db_and_tables


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_db_and_tables()
    yield


app = FastAPI(lifespan=lifespan)

app.include_router(exercises_router, prefix="/api", tags=["exercises"])
app.include_router(sets_router, prefix="/api", tags=["sets"])
app.include_router(workouts_router, prefix="/api", tags=["workouts"])
app.include_router(auth_router, prefix="/api", tags=["auth"])
