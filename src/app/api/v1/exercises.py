# ruff: noqa: RUF002

import logging
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.db import get_async_session
from app.models.tables import (
    BodyZone,
    ExercisesInfo,
    ExercisesSets,
    Workout,
    WorkoutExercise,
    WorkoutTemplate,
    WorkoutTemplateExercises,
    WorkoutType,
)
from app.schemas.exercises import (
    ExerciseInfoCreate,
    ExerciseInfoRead,
    ExerciseInfoUpdate,
    SetCreate,
    SetRead,
    SetUpdate,
    WorkoutCreate,
    WorkoutExerciseCreate,
    WorkoutExerciseRead,
    WorkoutRead,
    WorkoutTemplateCreate,
    WorkoutTemplateRead,
    WorkoutTemplateUpdate,
    WorkoutUpdate,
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


@exercises_router.get(
    "/workout-templates",
    response_model=list[WorkoutTemplateRead],
)
async def list_workout_templates(
    user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[WorkoutTemplateRead]:
    """Получить список шаблонов тренировок текущего пользователя.

    Вход:
    - auth: Bearer JWT (обязателен)
    - query: `limit`, `offset`

    Выход (200):
    - `list[WorkoutTemplateRead]`: шаблоны текущего пользователя.
    """

    try:
        stmt = (
            select(WorkoutTemplate)
            .where(WorkoutTemplate.user_id == user.id)
            .options(selectinload(WorkoutTemplate.exercises_included))
            .offset(offset)
            .limit(limit)
        )
        res = await session.execute(stmt)
        templates = list(res.scalars().all())
        out: list[WorkoutTemplateRead] = []
        for t in templates:
            out.append(
                WorkoutTemplateRead(
                    template_id=t.template_id,
                    workout_type=t.workout_type or [],
                    user_id=t.user_id,
                    exercise_info_ids=[
                        e.exercise_info_id
                        for e in (t.exercises_included or [])
                    ],
                )
            )
        return out
    except SQLAlchemyError as err:
        logger.exception(
            "DB error while listing workout templates user_id=%s",
            user.id,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при получении шаблонов",
        ) from err


@exercises_router.get(
    "/workout-templates/{template_id}",
    response_model=WorkoutTemplateRead,
)
async def get_workout_template(
    template_id: int,
    user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> WorkoutTemplateRead:
    """Получить шаблон тренировки по ID (только для владельца).

    Вход:
    - path: `template_id` (int)
    - auth: Bearer JWT

    Выход:
    - 200: `WorkoutTemplateRead`
    - 403: если шаблон принадлежит другому пользователю
    - 404: если не найден
    """

    try:
        stmt = (
            select(WorkoutTemplate)
            .where(WorkoutTemplate.template_id == template_id)
            .options(selectinload(WorkoutTemplate.exercises_included))
        )
        res = await session.execute(stmt)
        template = res.scalar_one_or_none()
        if template is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Шаблон не найден",
            )
        if template.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Нет доступа к этому шаблону",
            )
        return WorkoutTemplateRead(
            template_id=template.template_id,
            workout_type=template.workout_type or [],
            user_id=template.user_id,
            exercise_info_ids=[
                e.exercise_info_id for e in (template.exercises_included or [])
            ],
        )
    except HTTPException:
        raise
    except SQLAlchemyError as err:
        logger.exception(
            "DB error while getting workout template id=%s", template_id
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при получении шаблона",
        ) from err


@exercises_router.post(
    "/workout-templates",
    response_model=WorkoutTemplateRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_workout_template(
    payload: WorkoutTemplateCreate,
    user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> WorkoutTemplateRead:
    """Создать шаблон тренировки и (опционально) привязать упражнения.

    Вход:
    - auth: Bearer JWT
    - body: `WorkoutTemplateCreate`
      - `workout_type`: список `WorkoutType` (может быть пустым)
      - `exercise_info_ids`: список ID упражнений-справочников
      (может быть пустым)

    Выход:
    - 201: `WorkoutTemplateRead`
    - 400: если переданы несуществующие `exercise_info_ids`
    - 500: при ошибке БД
    """

    try:
        template = WorkoutTemplate(
            user_id=user.id,
            workout_type=payload.workout_type or [],
        )
        session.add(template)
        await session.flush()

        if payload.exercise_info_ids:
            stmt = select(ExercisesInfo.exercise_info_id).where(
                ExercisesInfo.exercise_info_id.in_(payload.exercise_info_ids)
            )
            res = await session.execute(stmt)
            existing = {row[0] for row in res.all()}
            missing = sorted(set(payload.exercise_info_ids) - existing)
            if missing:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Не найдены ExercisesInfo id: {missing}",
                )
            for ex_id in dict.fromkeys(payload.exercise_info_ids):
                session.add(
                    WorkoutTemplateExercises(
                        workout_template_id=template.template_id,
                        exercise_info_id=ex_id,
                    )
                )

        await session.commit()

        stmt = (
            select(WorkoutTemplate)
            .where(WorkoutTemplate.template_id == template.template_id)
            .options(selectinload(WorkoutTemplate.exercises_included))
        )
        res = await session.execute(stmt)
        template = res.scalar_one()
        return WorkoutTemplateRead(
            template_id=template.template_id,
            workout_type=template.workout_type or [],
            user_id=template.user_id,
            exercise_info_ids=[
                e.exercise_info_id for e in (template.exercises_included or [])
            ],
        )
    except HTTPException:
        await session.rollback()
        raise
    except SQLAlchemyError as err:
        await session.rollback()
        logger.exception(
            "DB error while creating workout template user_id=%s",
            user.id,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при создании шаблона",
        ) from err


@exercises_router.patch(
    "/workout-templates/{template_id}",
    response_model=WorkoutTemplateRead,
)
async def update_workout_template(
    template_id: int,
    payload: WorkoutTemplateUpdate,
    user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> WorkoutTemplateRead:
    """Изменить шаблон тренировки (типы и/или список упражнений).

    Вход:
    - path: `template_id` (int)
    - auth: Bearer JWT
    - body: `WorkoutTemplateUpdate` (все поля опциональны)

    Выход:
    - 200: `WorkoutTemplateRead`
    - 403/404: если нет доступа / не найдено
    - 400: если `exercise_info_ids` содержат несуществующие ID
    """

    try:
        stmt = (
            select(WorkoutTemplate)
            .where(WorkoutTemplate.template_id == template_id)
            .options(selectinload(WorkoutTemplate.exercises_included))
        )
        res = await session.execute(stmt)
        template = res.scalar_one_or_none()
        if template is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Шаблон не найден",
            )
        if template.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Нет доступа к этому шаблону",
            )

        data = payload.model_dump(exclude_unset=True)
        if "workout_type" in data:
            template.workout_type = data["workout_type"] or []

        if "exercise_info_ids" in data:
            ids = data["exercise_info_ids"] or []
            if ids:
                stmt = select(ExercisesInfo.exercise_info_id).where(
                    ExercisesInfo.exercise_info_id.in_(ids)
                )
                res = await session.execute(stmt)
                existing = {row[0] for row in res.all()}
                missing = sorted(set(ids) - existing)
                if missing:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Не найдены ExercisesInfo id: {missing}",
                    )

            await session.execute(
                delete(WorkoutTemplateExercises).where(
                    WorkoutTemplateExercises.workout_template_id == template_id
                )
            )
            for ex_id in dict.fromkeys(ids):
                session.add(
                    WorkoutTemplateExercises(
                        workout_template_id=template_id,
                        exercise_info_id=ex_id,
                    )
                )

        await session.commit()

        stmt = (
            select(WorkoutTemplate)
            .where(WorkoutTemplate.template_id == template_id)
            .options(selectinload(WorkoutTemplate.exercises_included))
        )
        res = await session.execute(stmt)
        template = res.scalar_one()
        return WorkoutTemplateRead(
            template_id=template.template_id,
            workout_type=template.workout_type or [],
            user_id=template.user_id,
            exercise_info_ids=[
                e.exercise_info_id for e in (template.exercises_included or [])
            ],
        )
    except HTTPException:
        await session.rollback()
        raise
    except SQLAlchemyError as err:
        await session.rollback()
        logger.exception(
            "DB error while updating workout template id=%s", template_id
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при обновлении шаблона",
        ) from err


@exercises_router.delete(
    "/workout-templates/{template_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_workout_template(
    template_id: int,
    user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> None:
    """Удалить шаблон тренировки (только для владельца).

    Вход:
    - path: `template_id` (int)
    - auth: Bearer JWT

    Выход:
    - 204: удалено
    - 403/404: нет доступа / не найдено
    - 500: ошибка БД
    """

    try:
        template = await session.get(WorkoutTemplate, template_id)
        if template is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Шаблон не найден",
            )
        if template.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Нет доступа к этому шаблону",
            )
        await session.delete(template)
        await session.commit()
        return None
    except HTTPException:
        raise
    except SQLAlchemyError as err:
        await session.rollback()
        logger.exception(
            "DB error while deleting workout template id=%s", template_id
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при удалении шаблона",
        ) from err


@exercises_router.post(
    "/workout-templates/{template_id}/create-workout-today",
    response_model=WorkoutRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_workout_today_from_template(
    template_id: int,
    user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> WorkoutRead:
    """Создать новую тренировку “на сегодня” из шаблона.

    Вход:
    - path: `template_id` (int)
    - auth: Bearer JWT

    Выход:
    - 201: `WorkoutRead` — созданная тренировка
    - 403/404: нет доступа / шаблон не найден
    - 500: ошибка БД
    """

    try:
        stmt = (
            select(WorkoutTemplate)
            .where(WorkoutTemplate.template_id == template_id)
            .options(selectinload(WorkoutTemplate.exercises_included))
        )
        res = await session.execute(stmt)
        template = res.scalar_one_or_none()
        if template is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Шаблон не найден",
            )
        if template.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Нет доступа к этому шаблону",
            )

        workout = Workout(
            user_id=user.id,
            start=datetime.now(),
            workout_type=template.workout_type or [],
            is_deload=True,
        )
        session.add(workout)
        await session.flush()

        for ex in template.exercises_included or []:
            session.add(
                WorkoutExercise(
                    workout_id=workout.workout_id,
                    exercise_info_id=ex.exercise_info_id,
                )
            )

        await session.commit()
        await session.refresh(workout)
        return workout
    except HTTPException:
        await session.rollback()
        raise
    except SQLAlchemyError as err:
        await session.rollback()
        logger.exception(
            "DB error while creating workout today from template id=%s",
            template_id,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при создании тренировки из шаблона",
        ) from err


@exercises_router.get("/workouts", response_model=list[WorkoutRead])
async def list_workouts(
    user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[WorkoutRead]:
    """Получить список тренировок текущего пользователя.

    Вход:
    - auth: Bearer JWT
    - query: `limit`, `offset`

    Выход (200):
    - `list[WorkoutRead]`
    """

    try:
        stmt = (
            select(Workout)
            .where(Workout.user_id == user.id)
            .order_by(Workout.start.desc())
            .offset(offset)
            .limit(limit)
        )
        res = await session.execute(stmt)
        return list(res.scalars().all())
    except SQLAlchemyError as err:
        logger.exception("DB error while listing workouts user_id=%s", user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при получении тренировок",
        ) from err


@exercises_router.get("/workouts/{workout_id}", response_model=WorkoutRead)
async def get_workout(
    workout_id: int,
    user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> WorkoutRead:
    """Получить тренировку по ID (только для владельца).

    Вход:
    - path: `workout_id` (int)
    - auth: Bearer JWT

    Выход:
    - 200: `WorkoutRead`
    - 403/404: нет доступа / не найдено
    """

    try:
        workout = await session.get(Workout, workout_id)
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
        return workout
    except HTTPException:
        raise
    except SQLAlchemyError as err:
        logger.exception("DB error while getting workout id=%s", workout_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при получении тренировки",
        ) from err


@exercises_router.post(
    "/workouts",
    response_model=WorkoutRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_workout(
    payload: WorkoutCreate,
    user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> WorkoutRead:
    """Создать тренировку.

    Вход:
    - auth: Bearer JWT
    - body: `WorkoutCreate`

    Выход:
    - 201: `WorkoutRead`
    - 500: ошибка БД
    """

    try:
        workout = Workout(
            user_id=user.id,
            start=payload.start or datetime.now(),
            is_deload=payload.is_deload,
            workout_type=payload.workout_type or [],
            notes=payload.notes,
        )
        session.add(workout)
        await session.commit()
        await session.refresh(workout)
        return workout
    except SQLAlchemyError as err:
        await session.rollback()
        logger.exception("DB error while creating workout user_id=%s", user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при создании тренировки",
        ) from err


@exercises_router.patch("/workouts/{workout_id}", response_model=WorkoutRead)
async def update_workout(
    workout_id: int,
    payload: WorkoutUpdate,
    user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> WorkoutRead:
    """Изменить тренировку (partial update).

    Вход:
    - path: `workout_id` (int)
    - auth: Bearer JWT
    - body: `WorkoutUpdate`

    Выход:
    - 200: `WorkoutRead`
    - 403/404: нет доступа / не найдено
    - 500: ошибка БД
    """

    try:
        workout = await session.get(Workout, workout_id)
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
            setattr(workout, k, v)

        await session.commit()
        await session.refresh(workout)
        return workout
    except HTTPException:
        await session.rollback()
        raise
    except SQLAlchemyError as err:
        await session.rollback()
        logger.exception("DB error while updating workout id=%s", workout_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при обновлении тренировки",
        ) from err


@exercises_router.delete(
    "/workouts/{workout_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_workout(
    workout_id: int,
    user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> None:
    """Удалить тренировку (только для владельца).

    Вход:
    - path: `workout_id` (int)
    - auth: Bearer JWT

    Выход:
    - 204: удалено
    - 403/404: нет доступа / не найдено
    - 500: ошибка БД
    """

    try:
        workout = await session.get(Workout, workout_id)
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
        await session.delete(workout)
        await session.commit()
        return None
    except HTTPException:
        raise
    except SQLAlchemyError as err:
        await session.rollback()
        logger.exception("DB error while deleting workout id=%s", workout_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при удалении тренировки",
        ) from err


@exercises_router.get(
    "/workouts/{workout_id}/exercises",
    response_model=list[WorkoutExerciseRead],
)
async def list_workout_exercises(
    workout_id: int,
    user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> list[WorkoutExerciseRead]:
    """Получить список упражнений, включённых в тренировку.

    Вход:
    - path: `workout_id` (int)
    - auth: Bearer JWT

    Выход:
    - 200: `list[WorkoutExerciseRead]`
    - 403/404: нет доступа / тренировка не найдена
    """

    try:
        workout = await session.get(Workout, workout_id)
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

        stmt = select(WorkoutExercise).where(
            WorkoutExercise.workout_id == workout_id
        )
        res = await session.execute(stmt)
        return list(res.scalars().all())
    except HTTPException:
        raise
    except SQLAlchemyError as err:
        logger.exception(
            "DB error while listing workout exercises workout_id=%s",
            workout_id,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при получении упражнений тренировки",
        ) from err


@exercises_router.post(
    "/workouts/{workout_id}/exercises",
    response_model=WorkoutExerciseRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_exercise_to_workout(
    workout_id: int,
    payload: WorkoutExerciseCreate,
    user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> WorkoutExerciseRead:
    """Добавить упражнение в тренировку (создать `WorkoutExercise`).

    Вход:
    - path: `workout_id` (int)
    - auth: Bearer JWT
    - body: `WorkoutExerciseCreate` с полем `exercise_info_id`

    Выход:
    - 201: `WorkoutExerciseRead`
    - 400: если `ExercisesInfo` не существует
    - 403/404: нет доступа / тренировка не найдена
    """

    try:
        workout = await session.get(Workout, workout_id)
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

        ex = await session.get(ExercisesInfo, payload.exercise_info_id)
        if ex is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="ExercisesInfo не найден",
            )

        we = WorkoutExercise(
            workout_id=workout_id,
            exercise_info_id=payload.exercise_info_id,
        )
        session.add(we)
        await session.commit()
        await session.refresh(we)
        return we
    except HTTPException:
        await session.rollback()
        raise
    except SQLAlchemyError as err:
        await session.rollback()
        logger.exception(
            "DB error while adding exercise to workout workout_id=%s",
            workout_id,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при добавлении упражнения в тренировку",
        ) from err


@exercises_router.delete(
    "/workout-exercises/{workout_exercise_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_workout_exercise(
    workout_exercise_id: int,
    user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> None:
    """Удалить упражнение из тренировки (удалить `WorkoutExercise`).

    Вход:
    - path: `workout_exercise_id` (int)
    - auth: Bearer JWT

    Выход:
    - 204: удалено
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

        await session.delete(we)
        await session.commit()
        return None
    except HTTPException:
        raise
    except SQLAlchemyError as err:
        await session.rollback()
        logger.exception(
            "DB error while deleting workout_exercise id=%s",
            workout_exercise_id,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка базы данных при удалении упражнения из тренировки",
        ) from err


@exercises_router.get(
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


@exercises_router.post(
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


@exercises_router.patch("/sets/{set_id}", response_model=SetRead)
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


@exercises_router.delete(
    "/sets/{set_id}", status_code=status.HTTP_204_NO_CONTENT
)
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
