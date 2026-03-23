from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.tables import BodyZone, WorkoutType


class ExerciseInfoCreate(BaseModel):
    name: str = Field(min_length=1)
    description: str | None = None
    technique: str | None = None
    common_errors: str | None = None
    body_zone: BodyZone
    photos: list[str] | None = None
    videos: list[str] | None = None


class ExerciseInfoUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    description: str | None = None
    technique: str | None = None
    common_errors: str | None = None
    body_zone: BodyZone | None = None
    photos: list[str] | None = None
    videos: list[str] | None = None


class ExerciseInfoRead(BaseModel):
    exercise_info_id: int
    name: str
    description: str | None
    technique: str | None
    common_errors: str | None
    body_zone: BodyZone
    photos: list[str] | None
    videos: list[str] | None

    model_config = {"from_attributes": True}


class WorkoutTemplateCreate(BaseModel):
    workout_type: list[WorkoutType] = Field(default_factory=list)
    exercise_info_ids: list[int] = Field(default_factory=list)


class WorkoutTemplateUpdate(BaseModel):
    workout_type: list[WorkoutType] | None = None
    exercise_info_ids: list[int] | None = None


class WorkoutTemplateRead(BaseModel):
    template_id: int
    workout_type: list[WorkoutType]
    user_id: UUID
    exercise_info_ids: list[int] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class WorkoutCreate(BaseModel):
    is_deload: bool = True
    workout_type: list[WorkoutType] = Field(default_factory=list)
    notes: str | None = None
    start: datetime | None = None


class WorkoutUpdate(BaseModel):
    start: datetime | None = None
    end: datetime | None = None
    is_deload: bool | None = None
    workout_type: list[WorkoutType] | None = None
    notes: str | None = None


class WorkoutRead(BaseModel):
    workout_id: int
    start: datetime
    end: datetime | None
    is_deload: bool
    workout_type: list[WorkoutType]
    notes: str | None
    user_id: UUID

    model_config = {"from_attributes": True}


class WorkoutExerciseCreate(BaseModel):
    exercise_info_id: int


class WorkoutExerciseRead(BaseModel):
    workout_exercise_id: int
    workout_id: int
    exercise_info_id: int

    model_config = {"from_attributes": True}


class SetCreate(BaseModel):
    set_number: int = Field(ge=1)
    weight: float = Field(ge=0)
    is_warm_up: bool = False
    repetitions: int = Field(ge=0)
    notes: str | None = None


class SetUpdate(BaseModel):
    set_number: int | None = Field(default=None, ge=1)
    weight: float | None = Field(default=None, ge=0)
    is_warm_up: bool | None = None
    repetitions: int | None = Field(default=None, ge=0)
    notes: str | None = None


class SetRead(BaseModel):
    set_id: int
    workout_exercises_id: int
    set_number: int
    weight: float
    is_warm_up: bool
    repetitions: int
    notes: str | None

    model_config = {"from_attributes": True}
