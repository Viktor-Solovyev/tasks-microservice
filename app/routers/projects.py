from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.exceptions import ConflictError, NotFoundError
from app.models import Project, Task
from app.schemas import (
    MessageResponse,
    ProjectCreate,
    ProjectDetailResponse,
    ProjectResponse,
    ProjectUpdate,
    TaskResponse,
)

router = APIRouter(prefix="/projects", tags=["Projects"])


def _get_project_or_404(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise NotFoundError("Project", project_id)
    return project


def _project_to_response(project: Project, tasks_count: int) -> ProjectResponse:
    return ProjectResponse(
        id=project.id,
        name=project.name,
        description=project.description,
        tasks_count=tasks_count,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new project",
)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)) -> ProjectResponse:
    existing = db.scalar(select(Project).where(Project.name == payload.name))
    if existing is not None:
        raise ConflictError(f"Project with name '{payload.name}' already exists")

    project = Project(name=payload.name, description=payload.description)
    db.add(project)
    db.commit()
    db.refresh(project)
    return _project_to_response(project, tasks_count=0)


@router.get(
    "",
    response_model=list[ProjectResponse],
    summary="List all projects",
)
def list_projects(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[ProjectResponse]:
    stmt = (
        select(Project, func.count(Task.id).label("tasks_count"))
        .outerjoin(Task, Task.project_id == Project.id)
        .group_by(Project.id)
        .order_by(Project.id)
        .offset(offset)
        .limit(limit)
    )
    rows = db.execute(stmt).all()
    return [_project_to_response(project, tasks_count=count) for project, count in rows]


@router.get(
    "/{project_id}",
    response_model=ProjectDetailResponse,
    summary="Get project details with its tasks",
)
def get_project(
    project_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
) -> ProjectDetailResponse:
    stmt = (
        select(Project)
        .options(selectinload(Project.tasks))
        .where(Project.id == project_id)
    )
    project = db.scalar(stmt)
    if project is None:
        raise NotFoundError("Project", project_id)

    return ProjectDetailResponse(
        id=project.id,
        name=project.name,
        description=project.description,
        tasks_count=len(project.tasks),
        created_at=project.created_at,
        updated_at=project.updated_at,
        tasks=[TaskResponse.model_validate(task) for task in project.tasks],
    )


@router.patch(
    "/{project_id}",
    response_model=ProjectResponse,
    summary="Partially update a project",
)
def update_project(
    payload: ProjectUpdate,
    project_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    project = _get_project_or_404(db, project_id)

    if "name" in payload.model_fields_set and payload.name is not None:
        duplicate = db.scalar(
            select(Project).where(Project.name == payload.name, Project.id != project_id)
        )
        if duplicate is not None:
            raise ConflictError(f"Project with name '{payload.name}' already exists")
        project.name = payload.name

    if "description" in payload.model_fields_set:
        project.description = payload.description

    db.commit()
    db.refresh(project)
    tasks_count = db.scalar(
        select(func.count(Task.id)).where(Task.project_id == project.id)
    ) or 0
    return _project_to_response(project, tasks_count=tasks_count)


@router.delete(
    "/{project_id}",
    response_model=MessageResponse,
    summary="Delete a project and all its tasks",
)
def delete_project(
    project_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
) -> MessageResponse:
    project = _get_project_or_404(db, project_id)
    db.delete(project)
    db.commit()
    return MessageResponse(detail="Project deleted successfully", id=project_id)
