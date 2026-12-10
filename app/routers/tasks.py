from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.exceptions import NotFoundError
from app.models import Project, Task, TaskPriority, TaskStatus
from app.schemas import (
    MessageResponse,
    TaskCreate,
    TaskReplace,
    TaskResponse,
    TaskUpdate,
)

router = APIRouter(prefix="/tasks", tags=["Tasks"])


def _ensure_project_exists(db: Session, project_id: int) -> None:
    if db.get(Project, project_id) is None:
        raise NotFoundError("Project", project_id)


def _get_task_or_404(db: Session, task_id: int) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise NotFoundError("Task", task_id)
    return task


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new task inside a project",
)
def create_task(payload: TaskCreate, db: Session = Depends(get_db)) -> Task:
    _ensure_project_exists(db, payload.project_id)

    task = Task(
        title=payload.title,
        description=payload.description,
        status=payload.status.value,
        priority=payload.priority.value,
        project_id=payload.project_id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.get(
    "",
    response_model=list[TaskResponse],
    summary="List tasks with optional filtering",
)
def list_tasks(
    project_id: int | None = Query(default=None, gt=0),
    task_status: TaskStatus | None = Query(default=None, alias="status"),
    priority: TaskPriority | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[Task]:
    stmt = select(Task).order_by(Task.id)
    if project_id is not None:
        stmt = stmt.where(Task.project_id == project_id)
    if task_status is not None:
        stmt = stmt.where(Task.status == task_status.value)
    if priority is not None:
        stmt = stmt.where(Task.priority == priority.value)

    stmt = stmt.offset(offset).limit(limit)
    return list(db.scalars(stmt).all())


@router.get(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Get a task by ID",
)
def get_task(
    task_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
) -> Task:
    return _get_task_or_404(db, task_id)


@router.put(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Fully replace a task",
)
def replace_task(
    payload: TaskReplace,
    task_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
) -> Task:
    task = _get_task_or_404(db, task_id)
    _ensure_project_exists(db, payload.project_id)

    task.title = payload.title
    task.description = payload.description
    task.status = payload.status.value
    task.priority = payload.priority.value
    task.project_id = payload.project_id

    db.commit()
    db.refresh(task)
    return task


@router.patch(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Partially update a task",
)
def update_task(
    payload: TaskUpdate,
    task_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
) -> Task:
    task = _get_task_or_404(db, task_id)

    if "project_id" in payload.model_fields_set and payload.project_id is not None:
        _ensure_project_exists(db, payload.project_id)
        task.project_id = payload.project_id
    if "title" in payload.model_fields_set and payload.title is not None:
        task.title = payload.title
    if "description" in payload.model_fields_set:
        task.description = payload.description
    if "status" in payload.model_fields_set and payload.status is not None:
        task.status = payload.status.value
    if "priority" in payload.model_fields_set and payload.priority is not None:
        task.priority = payload.priority.value

    db.commit()
    db.refresh(task)
    return task


@router.delete(
    "/{task_id}",
    response_model=MessageResponse,
    summary="Delete a task",
)
def delete_task(
    task_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
) -> MessageResponse:
    task = _get_task_or_404(db, task_id)
    db.delete(task)
    db.commit()
    return MessageResponse(detail="Task deleted successfully", id=task_id)
