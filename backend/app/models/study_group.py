from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Identity, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.user import User


class StudyGroup(Base):
    __tablename__ = "study_groups"
    __table_args__ = (
        CheckConstraint("capacity BETWEEN 2 AND 50", name="capacity_range"),
        # Functional index matching the case-insensitive subject filter.
        Index("ix_study_groups_subject_lower", text("lower(subject)")),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    organiser_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    title: Mapped[str] = mapped_column(String(100))
    subject: Mapped[str] = mapped_column(String(50))
    description: Mapped[str] = mapped_column(String(1000), default="", server_default="")
    capacity: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    organiser: Mapped[User] = relationship()
