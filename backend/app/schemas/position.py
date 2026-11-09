from sqlalchemy import String
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from app.core.database import Base


class Position(Base):

    __tablename__ = "positions"

    id: Mapped[int] = mapped_column(
        primary_key=True,
    )

    title: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    employees: Mapped[list["Employee"]] = relationship(
        back_populates="position",
    )

    def __repr__(self):
        return f"<Position(id={self.id}, title={self.title})>"