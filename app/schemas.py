from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from app.models import TaskPriority, TaskStatus


def _strip_if_str(value: object) -> object:
    if isinstance(value, str):
        return value.strip()
    return value


def _strip_optional_str(value: object) -> object:
    if isinstance(value, str):
        stripped = value.strip()
        return stripped if stripped else None
    return value


StrippedName = Annotated[
    str,
    BeforeValidator(_strip_if_str),
    Field(min_length=1, max_length=100),
]
StrippedTitle = Annotated[
    str,
    BeforeValidator(_strip_if_str),
    Field(min_length=1, max_length=150),
]
BoundedDescriptionStr = Annotated[str, Field(max_length=2000)]
OptionalDescription = Annotated[
    BoundedDescriptionStr | None,
    BeforeValidator(_strip_optional_str),
]


class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: StrippedName
    description: OptionalDescription = None


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[
        Annotated[str, Field(min_length=1, max_length=100)] | None,
        BeforeValidator(_strip_if_str),
    ] = None
    description: OptionalDescription = None

    @model_validator(mode="after")
    def validate_payload(self) -> "ProjectUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for update")
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("Field 'name' cannot be null")
        return self


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: StrippedTitle
    description: OptionalDescription = None
    status: TaskStatus = TaskStatus.TODO
    priority: TaskPriority = TaskPriority.MEDIUM
    project_id: int = Field(..., gt=0)


class TaskReplace(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: StrippedTitle
    description: OptionalDescription = None
    status: TaskStatus
    priority: TaskPriority
    project_id: int = Field(..., gt=0)


class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[
        Annotated[str, Field(min_length=1, max_length=150)] | None,
        BeforeValidator(_strip_if_str),
    ] = None
    description: OptionalDescription = None
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    project_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_payload(self) -> "TaskUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for update")
        for non_nullable in ("title", "status", "priority", "project_id"):
            if non_nullable in self.model_fields_set and getattr(self, non_nullable) is None:
                raise ValueError(f"Field '{non_nullable}' cannot be null")
        return self


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    project_id: int
    created_at: datetime
    updated_at: datetime


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    tasks_count: int = 0
    created_at: datetime
    updated_at: datetime


class ProjectDetailResponse(ProjectResponse):
    tasks: list[TaskResponse] = Field(default_factory=list)


class MessageResponse(BaseModel):
    detail: str
    id: int | None = None


class ErrorDetail(BaseModel):
    field: str
    message: str
    type: str


class ErrorResponse(BaseModel):
    error: str
    message: str
    details: list[ErrorDetail] | None = None
