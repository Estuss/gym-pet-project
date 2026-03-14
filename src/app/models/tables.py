import enum
from datetime import datetime
from uuid import UUID

from fastapi_users.db import (
    SQLAlchemyBaseUserTableUUID,
)
from sqlalchemy import (
    ARRAY,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(SQLAlchemyBaseUserTableUUID, Base):
    pass


# На какие мышцы
class BodyZone(enum.Enum):
    LEGS = "Ноги"
    BICEPS = "Бицепсы"
    TRICEPS = "Трицепсы"
    BACK = "Спина"
    CHEST = "Грудь"
    SHOULDERS = "Плечи"
    ABS = "Пресс"


# Разделение по частям тела
class WorkoutType(enum.Enum):
    LEGS = "Ног"
    BICEPS = "Бицепсов"
    TRICEPS = "Трицепсов"
    BACK = "Спины"
    CHEST = "Груди"
    SHOULDERS = "Плечей"
    ABS = "Пресса"
    FULL_BODY = "Full Body"
    OTHER = "Другое"


# Используем декларативный способ описания моделей (можно императивно)
class Workout(Base):
    __tablename__ = "workouts"

    # В коде - workout_id, в БД - id
    workout_id: Mapped[int] = mapped_column(
        "id", Integer, primary_key=True, index=True
    )
    start: Mapped[datetime] = mapped_column(DateTime, default=datetime.now())
    end: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    is_deload: Mapped[bool] = mapped_column(default=True)
    workout_type: Mapped[list[WorkoutType]] = mapped_column(
        ARRAY(Enum(WorkoutType)), default=WorkoutType.OTHER
    )
    notes: Mapped[str] = mapped_column(String, nullable=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("user.id"))


class WorkoutExercise(Base):
    __tablename__ = "workout_exercises"

    workout_exercise_id: Mapped[int] = mapped_column(
        "id", Integer, primary_key=True, index=True
    )
    workout_id: Mapped[int] = mapped_column(ForeignKey("workouts.id"))
    exercise_info_id: Mapped[int] = mapped_column(
        ForeignKey("exercises_info.id")
    )


class ExercisesInfo(Base):
    __tablename__ = "exercises_info"

    exercise_info_id: Mapped[int] = mapped_column(
        "id", Integer, primary_key=True, index=True
    )
    name: Mapped[str] = mapped_column(String)
    description: Mapped[str] = mapped_column(String, nullable=True)
    technique: Mapped[str] = mapped_column(String, nullable=True)
    common_errors: Mapped[str] = mapped_column(String, nullable=True)
    body_zone: Mapped[BodyZone] = mapped_column(Enum(BodyZone))
    photos: Mapped[list[str]] = mapped_column(ARRAY(String), nullable=True)
    videos: Mapped[list[str]] = mapped_column(ARRAY(String), nullable=True)

    workout_templates: Mapped[list["WorkoutTemplate"]] = relationship(
        back_populates="exercises_included",
        secondary="workout_template_exercises",
    )


class ExercisesSets(Base):
    __tablename__ = "sets"

    set_id: Mapped[int] = mapped_column(
        "id", Integer, primary_key=True, index=True
    )
    workout_exercises_id: Mapped[int] = mapped_column(
        ForeignKey("workout_exercises.id")
    )
    set_number: Mapped[int] = mapped_column(Integer)
    weight: Mapped[float] = mapped_column(Float)
    is_warm_up: Mapped[bool] = mapped_column(Boolean, default=False)
    repetitions: Mapped[int] = mapped_column(Integer)
    notes: Mapped[str] = mapped_column(String, nullable=True)


class WorkoutTemplate(Base):
    __tablename__ = "workout_templates"

    template_id: Mapped[int] = mapped_column(
        "id", Integer, primary_key=True, index=True
    )
    workout_type: Mapped[list[WorkoutType]] = mapped_column(
        ARRAY(Enum(WorkoutType)), default=WorkoutType.OTHER
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("user.id"))

    exercises_included: Mapped[list["ExercisesInfo"]] = relationship(
        back_populates="workout_templates",
        secondary="workout_template_exercises",
    )


class WorkoutTemplateExercises(Base):
    __tablename__ = "workout_template_exercises"

    workout_template_id = mapped_column(
        ForeignKey("workout_templates.id", ondelete="CASCADE"),
        primary_key=True,
    )
    exercise_info_id = mapped_column(
        ForeignKey("exercises_info.id", ondelete="CASCADE"), primary_key=True
    )
