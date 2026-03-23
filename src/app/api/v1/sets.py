import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db import get_async_session
from app.models.tables import (
    ExercisesSets,
    Workout,
    WorkoutExercise,
)
from app.schemas.exercises import (
    SetCreate,
    SetRead,
    SetUpdate,
)
from app.users import User, current_active_user

sets_router = APIRouter()

logger = logging.getLogger(__name__)


@sets_router.get(
    "/workout-exercises/{workout_exercise_id}/sets",
    response_model=list[SetRead],
)
async def list_sets(
    workout_exercise_id: int,
    user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> list[SetRead]:
    """Получить список подходов (`ExercisesSets`) по `workout_exercise_id`.


    Вход:

    - path: `workout_exercise_id` (int)

    - auth: Bearer JWT


    Выход:

    - 200: `list[SetRead]`

    - 403/404: нет доступа / не найдено

    """

    try:
        we = await session.get(WorkoutExercise, workout_exercise_id)

        if we is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Упражнение тренировки не найдено",
            )

        workout = await session.get(Workout, we.workout_id)

        if workout is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Тренировка не найдена",
            )

        if workout.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Нет доступа к этой тренировке",
            )

        stmt = (
            select(ExercisesSets)
            .where(ExercisesSets.workout_exercises_id == workout_exercise_id)
            .order_by(ExercisesSets.set_number.asc())
        )

        res = await session.execute(stmt)

        return list(res.scalars().all())

    except HTTPException:
        raise

    except SQLAlchemyError as err:
        logger.exception(
            "DB error while listing sets workout_exercise_id=%s",
            workout_exercise_id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при получении подходов",
        ) from err


@sets_router.post(
    "/workout-exercises/{workout_exercise_id}/sets",
    response_model=SetRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_set(
    workout_exercise_id: int,
    payload: SetCreate,
    user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> SetRead:
    """Создать подход (`ExercisesSets`) для упражнения тренировки.


    Вход:

    - path: `workout_exercise_id` (int)

    - auth: Bearer JWT

    - body: `SetCreate`


    Выход:

    - 201: `SetRead`

    - 403/404: нет доступа / не найдено

    - 500: ошибка БД

    """

    try:
        we = await session.get(WorkoutExercise, workout_exercise_id)

        if we is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Упражнение тренировки не найдено",
            )

        workout = await session.get(Workout, we.workout_id)

        if workout is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Тренировка не найдена",
            )

        if workout.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Нет доступа к этой тренировке",
            )

        s = ExercisesSets(
            workout_exercises_id=workout_exercise_id, **payload.model_dump()
        )
        session.add(s)

        await session.commit()

        await session.refresh(s)
        return s

    except HTTPException:
        await session.rollback()
        raise

    except SQLAlchemyError as err:
        await session.rollback()

        logger.exception(
            "DB error while creating set workout_exercise_id=%s",
            workout_exercise_id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при создании подхода",
        ) from err


@sets_router.patch("/sets/{set_id}", response_model=SetRead)
async def update_set(
    set_id: int,
    payload: SetUpdate,
    user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> SetRead:
    """Изменить подход (`ExercisesSets`) по ID (partial update).


    Вход:

    - path: `set_id` (int)

    - auth: Bearer JWT

    - body: `SetUpdate`


    Выход:

    - 200: `SetRead`

    - 403/404: нет доступа / не найдено

    - 500: ошибка БД

    """

    try:
        s = await session.get(ExercisesSets, set_id)

        if s is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Подход не найден",
            )

        we = await session.get(WorkoutExercise, s.workout_exercises_id)

        if we is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Упражнение тренировки не найдено",
            )

        workout = await session.get(Workout, we.workout_id)

        if workout is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Тренировка не найдена",
            )

        if workout.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Нет доступа к этой тренировке",
            )

        data = payload.model_dump(exclude_unset=True)

        for k, v in data.items():
            setattr(s, k, v)

        await session.commit()

        await session.refresh(s)
        return s

    except HTTPException:
        await session.rollback()
        raise

    except SQLAlchemyError as err:
        await session.rollback()

        logger.exception("DB error while updating set id=%s", set_id)

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при обновлении подхода",
        ) from err


@sets_router.delete("/sets/{set_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_set(
    set_id: int,
    user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> None:
    """Удалить подход (`ExercisesSets`) по ID.


    Вход:

    - path: `set_id` (int)

    - auth: Bearer JWT


    Выход:

    - 204: удалено

    - 403/404: нет доступа / не найдено

    - 500: ошибка БД

    """

    try:
        s = await session.get(ExercisesSets, set_id)

        if s is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Подход не найден",
            )

        we = await session.get(WorkoutExercise, s.workout_exercises_id)

        if we is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Упражнение тренировки не найдено",
            )

        workout = await session.get(Workout, we.workout_id)

        if workout is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Тренировка не найдена",
            )

        if workout.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Нет доступа к этой тренировке",
            )

        await session.delete(s)

        await session.commit()

        return None

    except HTTPException:
        raise

    except SQLAlchemyError as err:
        await session.rollback()

        logger.exception("DB error while deleting set id=%s", set_id)

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при удалении подхода",
        ) from err
