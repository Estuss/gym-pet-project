import os
from collections.abc import AsyncGenerator
from typing import Annotated

from dotenv import load_dotenv
from fastapi import Depends
from fastapi_users.db import (
    SQLAlchemyUserDatabase,
)
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.models.tables import Base, User

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

if DATABASE_URL is None:
    raise ValueError("Не указан адрес базы данных")

engine = create_async_engine(
    DATABASE_URL,
    echo=True,  # pool_size=5, max_overflow=10
)
async_session_maker = async_sessionmaker(engine, expire_on_commit=False)


async def create_db_and_tables() -> None:
    async with (
        engine.begin() as conn
    ):  # или engine.connect()(если не нужен автоматический commit)
        await conn.run_sync(Base.metadata.create_all)

        # result = conn.execute(text("SQL запрос"))
        # result.all()
        # result.first()
        # result.one()
        # все методы возвращают кортеж


async def get_async_session() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_maker() as session:
        yield session


async def get_user_db(
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> SQLAlchemyUserDatabase:
    yield SQLAlchemyUserDatabase(session, User)
