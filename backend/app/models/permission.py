from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.associations import role_permissions


class Permission(Base):
    """Identified by resource + action, e.g. attendance:read, face:delete."""

    __tablename__ = "permissions"

    id: Mapped[int] = mapped_column(primary_key=True)
    resource: Mapped[str] = mapped_column(String(100), nullable=False)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255))

    roles: Mapped[list["Role"]] = relationship(
        secondary=role_permissions, back_populates="permissions"
    )

    __table_args__ = (UniqueConstraint("resource", "action", name="resource_action"),)

    @property
    def code(self) -> str:
        return f"{self.resource}:{self.action}"

    def __repr__(self):
        return f"<Permission({self.code})>"
