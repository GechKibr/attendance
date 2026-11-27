import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.deps import CurrentUser, DbSession, require_permission
from app.models.department import Department
from app.models.employee import Employee
from app.models.position import Position
from app.models.user import User
from app.schemas.department import DepartmentCreate, DepartmentOut, DepartmentUpdate
from app.schemas.employee import EmployeeCreate, EmployeeOut, EmployeeUpdate
from app.schemas.position import PositionCreate, PositionOut, PositionUpdate

router = APIRouter(tags=["employees"])

# ---------------------------------------------------------------------------
# Profile photo helpers
# ---------------------------------------------------------------------------
_PHOTO_DIR_NAME = "profile_photos"
_PHOTO_MAX_BYTES = 5 * 1_024 * 1_024   # 5 MB
_PHOTO_MAGIC: dict[bytes, str] = {
    b"\xff\xd8\xff": ".jpg",
    b"\x89PNG\r\n\x1a\n": ".png",
    b"RIFF": ".webp",   # RIFF????WEBP — checked fully in _sniff_photo
}


def _sniff_photo(head: bytes) -> str:
    """Return the file extension for JPEG/PNG/WebP, or raise 415."""
    if head[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return ".webp"
    raise HTTPException(
        status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        "Profile photo must be a JPEG, PNG, or WebP image.",
    )


def _photo_storage_dir() -> Path:
    """Return (and create) the directory where profile photos are stored."""
    d = settings.storage_dir / _PHOTO_DIR_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def _add_photo_url(employee: Employee, request: Request) -> EmployeeOut:
    """Serialise Employee → EmployeeOut and populate profile_photo_url."""
    out = EmployeeOut.model_validate(employee)
    if employee.profile_photo_path:
        out.profile_photo_url = str(
            request.url_for("get_employee_photo", employee_id=employee.id)
        )
    return out


def _can_manage_own_photo(user: User, employee_id: int) -> bool:
    """True if the user is linked to this employee record (self-service)."""
    return user.employee_id == employee_id


@router.get("/employees", response_model=list[EmployeeOut])
def list_employees(
    request: Request,
    db: DbSession,
    _: User = Depends(require_permission("employee", "read")),
    include_inactive: bool = False,
):
    stmt = (
        select(Employee)
        .options(selectinload(Employee.department), selectinload(Employee.position))
        .order_by(Employee.employee_code)
    )
    if not include_inactive:
        stmt = stmt.where(Employee.active.is_(True))
    return [_add_photo_url(e, request) for e in db.scalars(stmt).all()]


@router.post(
    "/employees", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED
)
def create_employee(
    request: Request,
    payload: EmployeeCreate,
    db: DbSession,
    _: User = Depends(require_permission("employee", "create")),
):
    employee = Employee(**payload.model_dump())
    db.add(employee)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Employee code or email already exists."
        ) from exc
    db.refresh(employee)
    return _add_photo_url(employee, request)


@router.get("/employees/{employee_id}", response_model=EmployeeOut)
def get_employee(
    employee_id: int,
    request: Request,
    db: DbSession,
    _: User = Depends(require_permission("employee", "read_own")),
):
    employee = db.scalar(
        select(Employee)
        .options(selectinload(Employee.department), selectinload(Employee.position))
        .where(Employee.id == employee_id)
    )
    if employee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Employee not found.")
    return _add_photo_url(employee, request)


@router.patch("/employees/{employee_id}", response_model=EmployeeOut)
def update_employee(
    employee_id: int,
    request: Request,
    payload: EmployeeUpdate,
    db: DbSession,
    _: User = Depends(require_permission("employee", "update")),
):
    employee = db.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Employee not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(employee, field, value)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Employee data conflicts with an existing record."
        ) from exc
    db.refresh(employee)
    return _add_photo_url(employee, request)


@router.post("/employees/{employee_id}/deactivate", response_model=EmployeeOut)
def deactivate_employee(
    employee_id: int,
    request: Request,
    db: DbSession,
    _: User = Depends(require_permission("employee", "deactivate")),
):
    employee = db.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Employee not found.")
    employee.active = False
    db.commit()
    return _add_photo_url(employee, request)


@router.post(
    "/employees/{employee_id}/profile-photo",
    response_model=EmployeeOut,
    summary="Upload or replace profile photo",
)
async def upload_employee_photo(
    employee_id: int,
    request: Request,
    db: DbSession,
    photo: UploadFile = File(..., description="JPEG, PNG, or WebP image; max 5 MB"),
    user: User = Depends(require_permission("employee", "read_own")),
):
    """Upload or replace the profile photo for an employee.

    Authorisation: users with *employee:update* may change any employee's photo.
    A user linked to their own employee record may change their own photo with
    only *employee:read_own*.
    """
    employee = db.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Employee not found.")

    # Check authorisation: either has employee:update, or is managing own photo
    has_update = user.has_permission("employee", "update")
    if not has_update and not _can_manage_own_photo(user, employee_id):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "You do not have permission to manage this employee's photo.",
        )

    # Read and validate content
    content = await photo.read(_PHOTO_MAX_BYTES + 1)
    if len(content) > _PHOTO_MAX_BYTES:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            "Profile photo must be 5 MB or smaller.",
        )
    if not content:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Uploaded file is empty.")

    ext = _sniff_photo(content[:12])  # validates magic bytes, raises 415 on mismatch

    # Save new file first, then swap the DB record, then delete the old file.
    # This order prevents losing the photo if the DB commit fails.
    storage_dir = _photo_storage_dir()
    new_filename = f"{uuid.uuid4().hex}{ext}"
    new_path = storage_dir / new_filename
    new_path.write_bytes(content)

    old_path_str = employee.profile_photo_path
    try:
        employee.profile_photo_path = str(new_path)
        db.commit()
    except Exception:
        db.rollback()
        new_path.unlink(missing_ok=True)
        raise

    # Clean up the old file only after a successful commit
    if old_path_str:
        Path(old_path_str).unlink(missing_ok=True)

    db.refresh(employee)
    return _add_photo_url(employee, request)


@router.get(
    "/employees/{employee_id}/profile-photo",
    name="get_employee_photo",
    summary="Retrieve profile photo",
    responses={200: {"content": {"image/jpeg": {}, "image/png": {}, "image/webp": {}}}},
)
def get_employee_photo(
    employee_id: int,
    db: DbSession,
    _: User = Depends(require_permission("employee", "read_own")),
):
    """Return the raw image bytes for an employee's profile photo.

    The URL returned in ``profile_photo_url`` points here. Auth is required so
    that unauthenticated users cannot enumerate employee photos.
    """
    employee = db.get(Employee, employee_id)
    if employee is None or not employee.profile_photo_path:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No profile photo found.")
    path = Path(employee.profile_photo_path)
    if not path.is_file():
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Profile photo file is missing from storage."
        )
    # Determine content-type from magic bytes for the response header
    head = path.read_bytes()[:12]
    try:
        ext = _sniff_photo(head)
    except HTTPException:
        ext = ".jpg"  # fall back; browser will handle it
    mime_map = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
    return FileResponse(path, media_type=mime_map.get(ext, "application/octet-stream"))


@router.delete(
    "/employees/{employee_id}/profile-photo",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete profile photo",
)
def delete_employee_photo(
    employee_id: int,
    db: DbSession,
    user: User = Depends(require_permission("employee", "read_own")),
):
    """Remove an employee's profile photo.

    Authorisation: users with *employee:update* may remove any employee's photo.
    A user linked to their own employee record may remove their own photo with
    only *employee:read_own*.
    """
    employee = db.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Employee not found.")

    has_update = user.has_permission("employee", "update")
    if not has_update and not _can_manage_own_photo(user, employee_id):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "You do not have permission to manage this employee's photo.",
        )

    if not employee.profile_photo_path:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No profile photo to delete.")

    path_str = employee.profile_photo_path
    employee.profile_photo_path = None
    db.commit()
    Path(path_str).unlink(missing_ok=True)


@router.get("/departments", response_model=list[DepartmentOut], tags=["departments"])
def list_departments(
    db: DbSession, _: User = Depends(require_permission("department", "read"))
):
    return db.scalars(select(Department).order_by(Department.name)).all()


@router.post(
    "/departments",
    response_model=DepartmentOut,
    status_code=status.HTTP_201_CREATED,
    tags=["departments"],
)
def create_department(
    payload: DepartmentCreate,
    db: DbSession,
    _: User = Depends(require_permission("department", "create")),
):
    department = Department(**payload.model_dump())
    db.add(department)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Department name already exists."
        ) from exc
    db.refresh(department)
    return department


@router.patch(
    "/departments/{department_id}", response_model=DepartmentOut, tags=["departments"]
)
def update_department(
    department_id: int,
    payload: DepartmentUpdate,
    db: DbSession,
    _: User = Depends(require_permission("department", "update")),
):
    department = db.get(Department, department_id)
    if department is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Department not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(department, field, value)
    db.commit()
    return department


@router.get("/positions", response_model=list[PositionOut], tags=["positions"])
def list_positions(
    db: DbSession, _: User = Depends(require_permission("position", "read"))
):
    return db.scalars(select(Position).order_by(Position.title)).all()


@router.post(
    "/positions",
    response_model=PositionOut,
    status_code=status.HTTP_201_CREATED,
    tags=["positions"],
)
def create_position(
    payload: PositionCreate,
    db: DbSession,
    _: User = Depends(require_permission("position", "create")),
):
    position = Position(**payload.model_dump())
    db.add(position)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Position title already exists."
        ) from exc
    db.refresh(position)
    return position


@router.patch(
    "/positions/{position_id}", response_model=PositionOut, tags=["positions"]
)
def update_position(
    position_id: int,
    payload: PositionUpdate,
    db: DbSession,
    _: User = Depends(require_permission("position", "update")),
):
    position = db.get(Position, position_id)
    if position is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Position not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(position, field, value)
    db.commit()
    return position
