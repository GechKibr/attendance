from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from app.core.database import Base

class Employee(Base):
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True, index=True)
    employee_code = Column(String, unique=True, index=True, nullable=False)
    full_name = Column(String, nullable=False)
    department = Column(String, nullable=False)
    email = Column(String, nullable=False)
    consent_at = Column(DateTime, nullable=False)
    active = Column(Boolean, default=True, nullable=False)
    created_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False
    )

    face_template = relationship("FaceTemplate", back_populates="employee", uselist=False, cascade="all, delete-orphan")
    attendance_records = relationship("AttendanceRecord", back_populates="employee")

class FaceTemplate(Base):
    __tablename__ = "face_templates"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False)
    embedding = Column(LargeBinary, nullable=False)  # 128 float32 numbers serialized
    created_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False
    )
    __table_args__ = (
        UniqueConstraint("employee_id", name="uq_face_template_employee"),
    )

    employee = relationship("Employee", back_populates="face_template")

class AttendanceRecord(Base):
    __tablename__ = "attendance_records"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False)
    work_date = Column(Date, nullable=False)
    check_in = Column(DateTime, nullable=True)
    check_out = Column(DateTime, nullable=True)
    status = Column(String, default="on_time", nullable=False)  # on_time, late
    match_score = Column(Float, nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "employee_id",
            "work_date",
            name="uq_employee_work_date",
        ),
        CheckConstraint(
            "status IN ('on_time', 'late')",
            name="ck_attendance_status",
        ),
    )
    employee = relationship("Employee", back_populates="attendance_records")

class ScanLog(Base):
    __tablename__ = "scan_logs"

    id = Column(Integer, primary_key=True, index=True)
    scanned_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False
    )
    matched_employee_id = Column(Integer, ForeignKey("employees.id"), nullable=True)
    score = Column(Float, nullable=True)
    action = Column(String, nullable=False)  # check_in, check_out
    result = Column(String, nullable=False)  # matched, unmatched, no_face, refused
    __table_args__ = (
        CheckConstraint(
            "action IN ('check_in', 'check_out')",
            name="ck_scan_log_action",
        ),
        CheckConstraint(
            "result IN ('matched', 'unmatched', 'no_face', 'refused')",
            name="ck_scan_log_result",
        ),
    )