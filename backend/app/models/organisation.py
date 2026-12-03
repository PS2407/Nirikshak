"""Centres, the central course catalogue, batches and module offerings."""

from datetime import date

from sqlalchemy import Boolean, Date, Enum, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import BatchMode


class Centre(TimestampMixin, Base):
    __tablename__ = "centres"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    city: Mapped[str | None] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class Course(TimestampMixin, Base):
    """A course in the central catalogue, shared by all centres (e.g. PGCP-AC)."""

    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    modules: Mapped[list["Module"]] = relationship(
        back_populates="course", order_by="Module.sequence", cascade="all, delete-orphan"
    )


class Module(TimestampMixin, Base):
    """A module (subject) of a course, defined centrally."""

    __tablename__ = "modules"
    __table_args__ = (UniqueConstraint("course_id", "code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(30))
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    sequence: Mapped[int] = mapped_column(Integer, default=1)
    hours: Mapped[int | None] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    course: Mapped[Course] = relationship(back_populates="modules")


class Batch(TimestampMixin, Base):
    """One run of a course at a centre, e.g. PGCP-AC Feb 2026 at CDAC Mumbai."""

    __tablename__ = "batches"
    __table_args__ = (UniqueConstraint("centre_id", "course_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    centre_id: Mapped[int] = mapped_column(ForeignKey("centres.id"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    mode: Mapped[BatchMode] = mapped_column(
        Enum(BatchMode, native_enum=False, length=20, values_callable=lambda e: [m.value for m in e])
    )
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    centre: Mapped[Centre] = relationship()
    course: Mapped[Course] = relationship()
    offerings: Mapped[list["ModuleOffering"]] = relationship(back_populates="batch", cascade="all, delete-orphan")


class ModuleOffering(TimestampMixin, Base):
    """A module as it runs in a specific batch, with its own dates and faculty."""

    __tablename__ = "module_offerings"
    __table_args__ = (UniqueConstraint("batch_id", "module_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("batches.id", ondelete="CASCADE"), index=True)
    module_id: Mapped[int] = mapped_column(ForeignKey("modules.id"), index=True)
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)

    batch: Mapped[Batch] = relationship(back_populates="offerings")
    module: Mapped[Module] = relationship()
    faculty: Mapped[list["FacultyAssignment"]] = relationship(back_populates="offering", cascade="all, delete-orphan")


class FacultyAssignment(TimestampMixin, Base):
    __tablename__ = "faculty_assignments"
    __table_args__ = (UniqueConstraint("offering_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    offering_id: Mapped[int] = mapped_column(ForeignKey("module_offerings.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)

    offering: Mapped[ModuleOffering] = relationship(back_populates="faculty")
    user: Mapped["User"] = relationship()  # noqa: F821
