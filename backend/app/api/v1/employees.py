from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.deps import DbSession, require_permission
from app.models.department import Department
from app.models.employee import Employee
from app.models.position import Position
from app.models.user import User
from app.schemas.department import DepartmentCreate, DepartmentOut, DepartmentUpdate
from app.schemas.employee import EmployeeCreate, EmployeeOut, EmployeeUpdate
from app.schemas.position import PositionCreate, PositionOut, PositionUpdate

router = APIRouter(tags=["employees"])


@router.get("/employees", response_model=list[EmployeeOut])
def list_employees(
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
    return db.scalars(stmt).all()


@router.post(
    "/employees", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED
)
def create_employee(
    payload: EmployeeCreate,
    db: DbSession,
    _: User = Depends(require_permission("employee", "write")),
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
    return employee


@router.get("/employees/{employee_id}", response_model=EmployeeOut)
def get_employee(
    employee_id: int,
    db: DbSession,
    _: User = Depends(require_permission("employee", "read")),
):
    employee = db.scalar(
        select(Employee)
        .options(selectinload(Employee.department), selectinload(Employee.position))
        .where(Employee.id == employee_id)
    )
    if employee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Employee not found.")
    return employee


@router.patch("/employees/{employee_id}", response_model=EmployeeOut)
def update_employee(
    employee_id: int,
    payload: EmployeeUpdate,
    db: DbSession,
    _: User = Depends(require_permission("employee", "write")),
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
    return employee


@router.post("/employees/{employee_id}/deactivate", response_model=EmployeeOut)
def deactivate_employee(
    employee_id: int,
    db: DbSession,
    _: User = Depends(require_permission("employee", "write")),
):
    employee = db.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Employee not found.")
    employee.active = False
    db.commit()
    return employee


@router.get("/departments", response_model=list[DepartmentOut], tags=["departments"])
def list_departments(
    db: DbSession, _: User = Depends(require_permission("departments", "read"))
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
    _: User = Depends(require_permission("department", "write")),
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
    _: User = Depends(require_permission("department", "write")),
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
    _: User = Depends(require_permission("position", "write")),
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
    _: User = Depends(require_permission("position", "write")),
):
    position = db.get(Position, position_id)
    if position is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Position not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(position, field, value)
    db.commit()
    return position
