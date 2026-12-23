from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.constants.auth import Role
from app.constants.tutoring import TeachingStyle
from app.models.db.base import Base


class Student(Base):
    """A learner profile and its login account."""

    __tablename__ = "students"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    username: Mapped[str | None] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(10), default=Role.LEARNER)
    teaching_style: Mapped[str] = mapped_column(String(20), default=TeachingStyle.EXAMPLE_FIRST)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
