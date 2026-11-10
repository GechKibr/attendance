from __future__ import annotations
from typing import Annotated
from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import require_permission
from app.models.employee import (
    EmployeeCreate,
    EmployeeResponse,
    EmployeeUpdate,
)
from app.schemas import (
    User,
    FaceTemplate ,
    Employee as EmployeeRecord,
    ) 
from .common import (
    check_duplicate_face,
    embedding_from_photos,
    employee_or_404,
    read_photos,
    save_template,
    server_now,
)


router = APIRouter(
    prefix="/api/employees",
    tags=["employees"],
)




def get_manager_employee(
    user: User,
    db: Session,
) -> EmployeeRecord:
    """Return the active employee record linked to a manager."""

    if user.employee_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Manager account is not linked to an employee.",
        )

    manager = (
        db.query(EmployeeRecord)
        .filter(
            EmployeeRecord.id == user.employee_id,
            EmployeeRecord.active.is_(True),
        )
        .first()
    )

    if manager is None or manager.department_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Manager employee record or department not found.",
        )

    return manager


def ensure_manager_department_access(
    user: User,
    employee: EmployeeRecord,
    db: Session,
) -> None:
    """Managers can access only employees in their department."""

    # HR admins have organization-wide employee access.
    if user.has_role("hr_admin"):
        return

    if not user.has_role("manager"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this employee.",
        )

    manager = get_manager_employee(user, db)

    if employee.department_id != manager.department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only access employees in your department.",
        )


def commit_or_conflict(
    db: Session,
    detail: str = "Employee data conflicts with an existing record.",
) -> None:
    """Commit a transaction and translate integrity errors."""

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
        ) from exc


# ---------------------------------------------------------
# 1. POST /api/employees
# Enroll employee
# ---------------------------------------------------------

@router.post(
    "",
    response_model=dict[str, int | str],
    status_code=status.HTTP_201_CREATED,
)
async def enroll_employee(
    employee: Annotated[
        EmployeeCreate,
        Depends(EmployeeCreate.as_form),
    ],
    photos: Annotated[list[UploadFile], File(...)],
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("employees", "create")),
) -> dict[str, int | str]:

    duplicate = (
        db.query(EmployeeRecord)
        .filter(
            EmployeeRecord.employee_code == employee.employee_code
        )
        .first()
    )

    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee code already exists.",
        )

    # Process uploaded photos.
    photo_bytes = await read_photos(photos)
    embedding = embedding_from_photos(photo_bytes)

    # Check whether another employee already has a similar template.
    check_duplicate_face(embedding, db)

    new_employee = EmployeeRecord(
        employee_code=employee.employee_code,
        first_name=employee.first_name,
        last_name=employee.last_name,
        email=str(employee.email),
        department_id=employee.department_id,
        position_id=employee.position_id,
        active=True,
    )

    try:
        db.add(new_employee)
        db.flush()

        save_template(new_employee, embedding, db)

        db.commit()
        db.refresh(new_employee)

    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee code, email, or another unique value already exists.",
        ) from exc

    return {
        "message": "Employee successfully enrolled.",
        "employee_id": new_employee.id,
    }


# ---------------------------------------------------------
# 2. GET /api/employees
# List employees
# ---------------------------------------------------------

@router.get(
    "",
    response_model=list[EmployeeResponse],
)
def list_employees(
    include_inactive: bool = False,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    user: User = Depends(
        require_permission("employees", "read")
    ),
    db: Session = Depends(get_db),
) -> list[EmployeeRecord]:

    query = db.query(EmployeeRecord)

    if not include_inactive:
        query = query.filter(
            EmployeeRecord.active.is_(True)
        )

    # Restrict managers to their own department.
    if not user.has_role("hr_admin"):
        manager = get_manager_employee(user, db)

        query = query.filter(
            EmployeeRecord.department_id == manager.department_id
        )

    return (
        query
        .order_by(EmployeeRecord.employee_code)
        .offset(skip)
        .limit(limit)
        .all()
    )


# ---------------------------------------------------------
# 3. GET /api/employees/{employee_id}
# Get employee
# ---------------------------------------------------------

@router.get(
    "/{employee_id}",
    response_model=EmployeeResponse,
)
def get_employee(
    employee_id: int,
    user: User = Depends(
        require_permission("employees", "read")
    ),
    db: Session = Depends(get_db),
) -> EmployeeRecord:

    employee = employee_or_404(employee_id, db)

    ensure_manager_department_access(
        user=user,
        employee=employee,
        db=db,
    )

    return employee


# ---------------------------------------------------------
# 4. PATCH /api/employees/{employee_id}
# Update employee
# ---------------------------------------------------------

@router.patch(
    "/{employee_id}",
    response_model=EmployeeResponse,
)
def update_employee(
    employee_id: int,
    employee: EmployeeUpdate,
    _: User = Depends(require_permission("employees", "update")),
    db: Session = Depends(get_db),
) -> EmployeeRecord:

    record = employee_or_404(employee_id, db)

    # Only fields explicitly supplied by the client are updated.
    update_data = employee.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields were provided for update.",
        )

    # Check employee-code uniqueness when changing the code.
    if "employee_code" in update_data:
        duplicate = (
            db.query(EmployeeRecord)
            .filter(
                EmployeeRecord.employee_code
                == update_data["employee_code"],
                EmployeeRecord.id != employee_id,
            )
            .first()
        )

        if duplicate is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Employee code already exists.",
            )

    # Never allow clients to update protected/internal fields.
    allowed_fields = {
        "employee_code",
        "first_name",
        "last_name",
        "email",
        "department_id",
        "position_id",
    }

    for field, value in update_data.items():
        if field not in allowed_fields:
            continue

        setattr(record, field, value)

    commit_or_conflict(
        db,
        detail="Employee code, email, or another unique value already exists.",
    )

    db.refresh(record)
    return record


# ---------------------------------------------------------
# 5. DELETE /api/employees/{employee_id}
# Deactivate employee
# ---------------------------------------------------------

@router.delete(
    "/{employee_id}",
    response_model=dict[str, str],
)
def deactivate_employee(
    employee_id: int,
    _: User = Depends(require_permission("employees", "delete")),
    db: Session = Depends(get_db),
) -> dict[str, str]:

    record = employee_or_404(employee_id, db)

    if not record.active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee is already inactive.",
        )

    try:
        record.active = False

        template = (
            db.query(FaceTemplate)
            .filter(
                FaceTemplate.employee_id == employee_id
            )
            .first()
        )

        if template is not None:
            db.delete(template)

        db.commit()

    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not deactivate employee.",
        ) from exc

    return {
        "message": "Employee deactivated successfully."
    }


# ---------------------------------------------------------
# 6. POST /api/employees/{employee_id}/faces
# Re-enroll face template
# ---------------------------------------------------------

@router.post(
    "/{employee_id}/faces",
    response_model=dict[str, int | str],
)
async def reenroll_employee(
    employee_id: int,
    photos: Annotated[list[UploadFile], File(...)],
    _: User = Depends(require_permission("employees", "update")),
    db: Session = Depends(get_db),
) -> dict[str, int | str]:

    record = employee_or_404(employee_id, db)

    if not record.active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Inactive employees cannot be re-enrolled.",
        )

    photo_bytes = await read_photos(photos)
    embedding = embedding_from_photos(photo_bytes)

    check_duplicate_face(
        embedding,
        db,
        excluded_employee_id=employee_id,
    )

    try:
        # save_template must UPDATE an existing template
        # or INSERT one if no template exists.
        save_template(record, embedding, db)

        db.commit()

    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not replace the face template.",
        ) from exc

    return {
        "message": "Face template successfully replaced.",
        "employee_id": record.id,
    }
