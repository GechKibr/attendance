from __future__ import annotations

from datetime import date, datetime, time, timedelta

from sqlalchemy.orm import Session

from app.schemas import Employee,EmployeeShift, Holiday, Shift


def holiday_on(day: date, db: Session) -> Holiday | None:
    """Return the holiday for a date, if one exists."""

    return (
        db.query(Holiday)
        .filter(Holiday.holiday_date == day)
        .first()
    )


def shift_for(
    employee_id: int,
    day: date,
    db: Session,
) -> Shift | None:
    """Find the shift assigned to an employee on a particular date."""

    assignment = (
        db.query(EmployeeShift)
        .filter(
            EmployeeShift.employee_id == employee_id,
            EmployeeShift.from_date <= day,
            (
                EmployeeShift.to_date.is_(None)
                | (EmployeeShift.to_date >= day)
            ),
        )
        .order_by(EmployeeShift.from_date.desc())
        .first()
    )

    return assignment.shift if assignment else None


def is_working_day(
    employee_id: int,
    day: date,
    db: Session,
) -> bool:
    """Check whether an employee is scheduled to work on a date."""

    if holiday_on(day, db):
        return False

    shift = shift_for(employee_id, day, db)

    if shift is None:
        return False

    return day.weekday() in shift.working_days


def _combine_with_timezone(
    day: date,
    clock_time: time,
    reference_datetime: datetime,
) -> datetime:
    """
    Combine a date and shift time using the datetime's timezone.

    This assumes the reference datetime has already been converted
    to the employee's local timezone.
    """

    return datetime.combine(
        day,
        clock_time,
        tzinfo=reference_datetime.tzinfo,
    )


def _shift_end_datetime(
    work_date: date,
    shift: Shift,
    reference_datetime: datetime,
) -> datetime:
    """Calculate the actual shift end, including overnight shifts."""

    end_date = work_date

    # Example: 22:00 -> 06:00 means the shift ends next day.
    if shift.end_time <= shift.start_time:
        end_date += timedelta(days=1)

    return _combine_with_timezone(
        end_date,
        shift.end_time,
        reference_datetime,
    )


def attendance_status(
    check_in: datetime,
    employee_id: int,
    db: Session,
) -> str:
    """
    Determine whether check-in is on time or late.

    Existing status values are preserved:
        holiday
        on_time
        late
    """

    work_date = check_in.date()

    if holiday_on(work_date, db):
        return "holiday"

    shift = shift_for(employee_id, work_date, db)

    if shift is None:
        return "on_time"

    if work_date.weekday() not in shift.working_days:
        return "on_time"

    deadline = (
        _combine_with_timezone(
            work_date,
            shift.start_time,
            check_in,
        )
        + timedelta(minutes=shift.grace_minutes)
    )

    return "on_time" if check_in <= deadline else "late"


def _shift_for_checkout(
    employee_id: int,
    check_out: datetime,
    db: Session,
) -> tuple[Shift | None, date | None]:
    """
    Find the shift relevant to checkout.

    Checks the checkout date and previous date so that an overnight
    shift assigned on Monday can be checked out on Tuesday.
    """

    checkout_date = check_out.date()

    candidates = [
        checkout_date,
        checkout_date - timedelta(days=1),
    ]

    for work_date in candidates:
        shift = shift_for(employee_id, work_date, db)

        if shift is None:
            continue

        end_datetime = _shift_end_datetime(
            work_date,
            shift,
            check_out,
        )

        start_datetime = _combine_with_timezone(
            work_date,
            shift.start_time,
            check_out,
        )

        if shift.end_time <= shift.start_time:
            end_datetime += timedelta(days=1)

        if start_datetime <= check_out <= end_datetime:
            return shift, work_date

    return None, None


def status_after_checkout(
    current_status: str,
    check_out: datetime,
    employee_id: int,
    db: Session,
) -> str:
    """
    Determine whether an employee checked out before shift end.

    Preserves the existing early_leave status.
    """

    shift, work_date = _shift_for_checkout(
        employee_id,
        check_out,
        db,
    )

    if shift is None or work_date is None:
        return current_status

    expected_end = _shift_end_datetime(
        work_date,
        shift,
        check_out,
    )

    if check_out < expected_end:
        return "early_leave"

    return current_status


def employee_in_department(
    employee_id: int,
    manager_employee_id: int,
    db: Session,
) -> bool:
    """
    Check whether an employee and manager belong to the same department.

    Uses one database query rather than fetching both employees
    separately.
    """

    employees = (
        db.query(Employee.id, Employee.department_id)
        .filter(
            Employee.id.in_(
                [employee_id, manager_employee_id]
            )
        )
        .all()
    )

    department_by_employee = {
        employee.id: employee.department_id
        for employee in employees
    }

    employee_department = department_by_employee.get(employee_id)
    manager_department = department_by_employee.get(
        manager_employee_id
    )

    return (
        employee_department is not None
        and manager_department is not None
        and employee_department == manager_department
    )