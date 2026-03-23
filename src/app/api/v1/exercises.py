# ruff: noqa: RUF002

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db import get_async_session
from app.models.tables import (
    BodyZone,
    ExercisesInfo,
    WorkoutType,
)
from app.schemas.exercises import (
    ExerciseInfoCreate,
    ExerciseInfoRead,
    ExerciseInfoUpdate,
)
from app.users import User, current_active_user

exercises_router = APIRouter()
logger = logging.getLogger(__name__)


@exercises_router.get("/authenticated-route")
async def authenticated_route(
    user: Annotated[User, Depends(current_active_user)],
):
    return {"message": f"Hello {user.email}!"}


@exercises_router.get("/enums/body-zones", response_model=list[str])
async def list_body_zones() -> list[str]:
    """Вернуть доступные значения `BodyZone`.

    Вход:
    - Нет.

    Выход (200):
    - `list[str]`: список значений зон тела (`"Ноги"`, `"Спина"`).
    """

    return [z.value for z in BodyZone]


@exercises_router.get("/enums/workout-types", response_model=list[str])
async def list_workout_types() -> list[str]:
    """Вернуть доступные значения `WorkoutType`.

    Вход:
    - Нет.

    Выход (200):
    - `list[str]`: список типов тренировок (например: `"Ног"`, `"Full Body"`).
    """

    return [t.value for t in WorkoutType]


@exercises_router.get("/exercises-info", response_model=list[ExerciseInfoRead])
async def list_exercises_info(
    session: Annotated[AsyncSession, Depends(get_async_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    body_zone: Annotated[BodyZone | None, Query()] = None,
) -> list[ExerciseInfoRead]:
    """Получить список справочных упражнений (`ExercisesInfo`).

    Вход (query):
    - `limit` (int, 1..200): сколько записей вернуть (по умолчанию 50).
    - `offset` (int, >=0): сколько записей пропустить (по умолчанию 0).
    - `body_zone` (BodyZone | None): фильтр по зоне тела.

    Выход (200):
    - `list[ExerciseInfoRead]`: список упражнений.
    """

    try:
        stmt = select(ExercisesInfo).offset(offset).limit(limit)
        if body_zone is not None:
            stmt = stmt.where(ExercisesInfo.body_zone == body_zone)
        res = await session.execute(stmt)
        return list(res.scalars().all())
    except SQLAlchemyError as err:
        logger.exception("DB error while listing exercises info")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при получении упражнений",
        ) from err


@exercises_router.get(
    "/exercises-info/{exercise_info_id}",
    response_model=ExerciseInfoRead,
)
async def get_exercise_info(
    exercise_info_id: int,
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> ExerciseInfoRead:
    """Получить упражнение-справочник (`ExercisesInfo`) по ID.

    Вход (path):
    - `exercise_info_id` (int): ID упражнения-справочника.

    Выход:
    - 200: `ExerciseInfoRead` — найденная запись.
    - 404: если запись не существует.
    """

    try:
        obj = await session.get(ExercisesInfo, exercise_info_id)
        if obj is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Упражнение не найдено",
            )
        return obj
    except HTTPException:
        raise
    except SQLAlchemyError as err:
        logger.exception(
            "DB error while getting exercise info id=%s",
            exercise_info_id,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при получении упражнения",
        ) from err


@exercises_router.post(
    "/exercises-info",
    response_model=ExerciseInfoRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_exercise_info(
    payload: ExerciseInfoCreate,
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> ExerciseInfoRead:
    """Создать новое упражнение-справочник (`ExercisesInfo`).

    Вход (body):
    - `ExerciseInfoCreate`: `name`, `body_zone` обязательны, остальное
      опционально.

    Выход:
    - 201: `ExerciseInfoRead` — созданная запись.
    - 500: при ошибке БД.
    """

    try:
        obj = ExercisesInfo(**payload.model_dump())
        session.add(obj)
        await session.commit()
        await session.refresh(obj)
        return obj
    except SQLAlchemyError as err:
        await session.rollback()
        logger.exception("DB error while creating exercise info")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при создании упражнения",
        ) from err


@exercises_router.patch(
    "/exercises-info/{exercise_info_id}",
    response_model=ExerciseInfoRead,
)
async def update_exercise_info(
    exercise_info_id: int,
    payload: ExerciseInfoUpdate,
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> ExerciseInfoRead:
    """Изменить упражнение-справочник (`ExercisesInfo`) по ID.

    Вход:
    - path: `exercise_info_id` (int)
    - body: `ExerciseInfoUpdate` (все поля опциональны)

    Выход:
    - 200: `ExerciseInfoRead`
    - 404: если запись не существует
    - 500: при ошибке БД
    """

    try:
        obj = await session.get(ExercisesInfo, exercise_info_id)
        if obj is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Упражнение не найдено",
            )

        data = payload.model_dump(exclude_unset=True)
        for k, v in data.items():
            setattr(obj, k, v)

        await session.commit()
        await session.refresh(obj)
        return obj
    except HTTPException:
        raise
    except SQLAlchemyError as err:
        await session.rollback()
        logger.exception(
            "DB error while updating exercise info id=%s",
            exercise_info_id,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при обновлении упражнения",
        ) from err


@exercises_router.delete(
    "/exercises-info/{exercise_info_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_exercise_info(
    exercise_info_id: int,
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> None:
    """Удалить упражнение-справочник (`ExercisesInfo`) по ID.

    Вход (path):
    - `exercise_info_id` (int): ID упражнения.

    Выход:
    - 204: успешно удалено.
    - 404: если записи не существует.
    - 500: при ошибке БД.
    """

    try:
        obj = await session.get(ExercisesInfo, exercise_info_id)
        if obj is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Упражнение не найдено",
            )
        await session.delete(obj)
        await session.commit()
        return None
    except HTTPException:
        raise
    except SQLAlchemyError as err:
        await session.rollback()
        logger.exception(
            "DB error while deleting exercise info id=%s",
            exercise_info_id,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при удалении упражнения",
        ) from err
