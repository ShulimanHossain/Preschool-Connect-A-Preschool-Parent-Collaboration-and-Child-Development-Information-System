"""SQLAlchemy mappings for the Increment 1 PostgreSQL schema."""
from datetime import date, datetime

from sqlalchemy import (BigInteger, Boolean, CheckConstraint, Date, DateTime, ForeignKey, ForeignKeyConstraint,
                        Index, Integer, SmallInteger, String, Text, UniqueConstraint, text)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('parent', 'teacher', 'admin', 'student')"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    must_change_password: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class Parent(Base):
    __tablename__ = "parents"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class Teacher(Base):
    __tablename__ = "teachers"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(30))
    hire_date: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class Authority(Base):
    __tablename__ = "authorities"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(30))
    designation: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class Student(Base):
    __tablename__ = "students"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("parents.id", ondelete="RESTRICT"), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    admission_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class AcademicYear(Base):
    __tablename__ = "academic_years"
    __table_args__ = (CheckConstraint("end_date > start_date", name="ck_academic_year_dates"),
                      CheckConstraint("status IN ('upcoming', 'active', 'completed')"),
                      Index("one_active_academic_year", "status", unique=True, postgresql_where=text("status = 'active'")))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    year_name: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'upcoming'"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class Class(Base):
    __tablename__ = "classes"
    __table_args__ = (UniqueConstraint("academic_year_id", "class_name"), UniqueConstraint("id", "academic_year_id"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    academic_year_id: Mapped[int] = mapped_column(ForeignKey("academic_years.id", ondelete="RESTRICT"), nullable=False)
    class_name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class Section(Base):
    __tablename__ = "sections"
    __table_args__ = (UniqueConstraint("academic_year_id", "class_id", "section_name"),
                      UniqueConstraint("id", "academic_year_id"), CheckConstraint("capacity > 0"),
                      ForeignKeyConstraint(["class_id", "academic_year_id"], ["classes.id", "classes.academic_year_id"], ondelete="RESTRICT"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    academic_year_id: Mapped[int] = mapped_column(ForeignKey("academic_years.id", ondelete="RESTRICT"), nullable=False)
    class_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    section_name: Mapped[str] = mapped_column(String(50), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("15"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class StudentEnrollment(Base):
    __tablename__ = "student_enrollments"
    __table_args__ = (UniqueConstraint("student_id", "academic_year_id"),
                      UniqueConstraint("id", "academic_year_id"),
                      ForeignKeyConstraint(["section_id", "academic_year_id"], ["sections.id", "sections.academic_year_id"], ondelete="RESTRICT"),
                      CheckConstraint("status IN ('active', 'completed', 'withdrawn')"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="RESTRICT"), nullable=False)
    academic_year_id: Mapped[int] = mapped_column(ForeignKey("academic_years.id", ondelete="RESTRICT"), nullable=False)
    section_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    enrollment_date: Mapped[date] = mapped_column(Date, nullable=False, server_default=text("CURRENT_DATE"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'active'"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class EnrollmentSectionHistory(Base):
    __tablename__ = "enrollment_section_history"
    __table_args__ = (ForeignKeyConstraint(["enrollment_id", "academic_year_id"], ["student_enrollments.id", "student_enrollments.academic_year_id"], ondelete="RESTRICT"),
                      ForeignKeyConstraint(["from_section_id", "academic_year_id"], ["sections.id", "sections.academic_year_id"], ondelete="RESTRICT"),
                      ForeignKeyConstraint(["to_section_id", "academic_year_id"], ["sections.id", "sections.academic_year_id"], ondelete="RESTRICT"),
                      CheckConstraint("from_section_id IS NULL OR from_section_id <> to_section_id"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    enrollment_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    academic_year_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    from_section_id: Mapped[int | None] = mapped_column(BigInteger)
    to_section_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    changed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    change_reason: Mapped[str | None] = mapped_column(Text)


class TeacherAssignment(Base):
    __tablename__ = "teacher_assignments"
    __table_args__ = (CheckConstraint("ended_at IS NULL OR ended_at > assigned_at"),
                      Index("uq_active_teacher_per_section", "section_id", unique=True, postgresql_where=text("ended_at IS NULL")),
                      Index("uq_active_section_per_teacher", "teacher_id", unique=True, postgresql_where=text("ended_at IS NULL")))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id", ondelete="RESTRICT"), nullable=False)
    section_id: Mapped[int] = mapped_column(ForeignKey("sections.id", ondelete="RESTRICT"), nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    assigned_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    ended_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    change_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class Attendance(Base):
    __tablename__ = "attendance"
    __table_args__ = (UniqueConstraint("enrollment_id", "attendance_date"),
                      CheckConstraint("status IN ('present', 'absent', 'late')"),
                      ForeignKeyConstraint(["enrollment_id", "academic_year_id"], ["student_enrollments.id", "student_enrollments.academic_year_id"], ondelete="RESTRICT"),
                      ForeignKeyConstraint(["section_id", "academic_year_id"], ["sections.id", "sections.academic_year_id"], ondelete="RESTRICT"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    enrollment_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    academic_year_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    section_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    remarks: Mapped[str | None] = mapped_column(Text)
    recorded_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    last_modified_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class AttendanceAudit(Base):
    __tablename__ = "attendance_audit"
    __table_args__ = (CheckConstraint("action_type IN ('created', 'updated')"),
                      CheckConstraint("old_status IS NULL OR old_status IN ('present', 'absent', 'late')"),
                      CheckConstraint("new_status IN ('present', 'absent', 'late')"),
                      CheckConstraint("(action_type = 'created' AND old_status IS NULL) OR (action_type = 'updated' AND old_status IS NOT NULL)"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    attendance_id: Mapped[int] = mapped_column(ForeignKey("attendance.id", ondelete="RESTRICT"), nullable=False)
    action_type: Mapped[str] = mapped_column(String(20), nullable=False)
    old_status: Mapped[str | None] = mapped_column(String(20))
    new_status: Mapped[str] = mapped_column(String(20), nullable=False)
    old_remarks: Mapped[str | None] = mapped_column(Text)
    new_remarks: Mapped[str | None] = mapped_column(Text)
    changed_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class DailyActivityReport(Base):
    __tablename__ = "daily_activity_reports"
    __table_args__ = (UniqueConstraint("enrollment_id", "report_date"),
                      ForeignKeyConstraint(["enrollment_id", "academic_year_id"], ["student_enrollments.id", "student_enrollments.academic_year_id"], ondelete="CASCADE"),
                      ForeignKeyConstraint(["section_id", "academic_year_id"], ["sections.id", "sections.academic_year_id"], ondelete="RESTRICT"),
                      CheckConstraint("homework_status IN ('completed', 'partial', 'not_completed', 'not_assigned')"),
                      CheckConstraint("focus_level IN ('excellent', 'good', 'needs_support')"),
                      CheckConstraint("participation IN ('active', 'moderate', 'quiet')"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    enrollment_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    academic_year_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    section_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    report_date: Mapped[date] = mapped_column(Date, nullable=False)
    homework_status: Mapped[str] = mapped_column(String(30), nullable=False)
    focus_level: Mapped[str] = mapped_column(String(30), nullable=False)
    participation: Mapped[str] = mapped_column(String(30), nullable=False)
    remarks: Mapped[str | None] = mapped_column(Text)
    recorded_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class CurriculumDocument(Base):
    __tablename__ = "curriculum_documents"
    __table_args__ = (UniqueConstraint("class_id", "academic_year_id"),
                      ForeignKeyConstraint(["class_id", "academic_year_id"], ["classes.id", "classes.academic_year_id"], ondelete="CASCADE"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    class_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    academic_year_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    uploaded_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class Announcement(Base):
    __tablename__ = "announcements"
    __table_args__ = (CheckConstraint("target_type IN ('school', 'class', 'section')"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    target_type: Mapped[str] = mapped_column(String(20), nullable=False)
    target_id: Mapped[int | None] = mapped_column(BigInteger)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class Meeting(Base):
    __tablename__ = "meetings"
    __table_args__ = (CheckConstraint("target_type IN ('section', 'parent')"), CheckConstraint("status IN ('scheduled', 'cancelled')"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    target_type: Mapped[str] = mapped_column(String(20), nullable=False)
    target_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    details: Mapped[str | None] = mapped_column(Text)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'scheduled'"))
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint("parent_id", "source_type", "source_id"),
                      CheckConstraint("source_type IN ('announcement', 'meeting', 'mission', 'badge')"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("parents.id", ondelete="CASCADE"), nullable=False)
    source_type: Mapped[str] = mapped_column(String(20), nullable=False)
    source_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class HomeMission(Base):
    __tablename__ = "home_missions"
    __table_args__ = (
        CheckConstraint("star_reward BETWEEN 1 AND 3"),
        CheckConstraint("status IN ('active', 'closed')"),
        CheckConstraint("due_date >= start_date"),
        ForeignKeyConstraint(["section_id", "academic_year_id"], ["sections.id", "sections.academic_year_id"], ondelete="RESTRICT"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    section_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    academic_year_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    instructions: Mapped[str] = mapped_column(Text, nullable=False)
    star_reward: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("2"))
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    requires_review: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'active'"))
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class MissionSubmission(Base):
    __tablename__ = "mission_submissions"
    __table_args__ = (
        UniqueConstraint("mission_id", "enrollment_id"),
        CheckConstraint("status IN ('done', 'approved', 'redo')"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    mission_id: Mapped[int] = mapped_column(ForeignKey("home_missions.id", ondelete="CASCADE"), nullable=False)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("student_enrollments.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'done'"))
    parent_note: Mapped[str | None] = mapped_column(String(500))
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    teacher_feedback: Mapped[str | None] = mapped_column(String(255))


class StarEvent(Base):
    __tablename__ = "star_events"
    __table_args__ = (
        CheckConstraint("category IN ('kindness','sharing','listening','tidy_up','effort','teamwork','good_behavior','home_mission')"),
        CheckConstraint("points BETWEEN 1 AND 3"),
        CheckConstraint("source IN ('teacher', 'mission')"),
        CheckConstraint("(voided_at IS NULL) = (voided_by_user_id IS NULL)"),
        ForeignKeyConstraint(["enrollment_id", "academic_year_id"], ["student_enrollments.id", "student_enrollments.academic_year_id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(["section_id", "academic_year_id"], ["sections.id", "sections.academic_year_id"], ondelete="RESTRICT"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    enrollment_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    academic_year_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    section_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False)
    points: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("1"))
    note: Mapped[str | None] = mapped_column(String(255))
    awarded_on: Mapped[date] = mapped_column(Date, nullable=False, server_default=text("CURRENT_DATE"))
    source: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'teacher'"))
    mission_submission_id: Mapped[int | None] = mapped_column(ForeignKey("mission_submissions.id", ondelete="SET NULL"), unique=True)
    awarded_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    voided_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    void_reason: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class BadgeDefinition(Base):
    __tablename__ = "badge_definitions"
    __table_args__ = (
        CheckConstraint("rule_type IN ('total_stars','category_stars','attendance_streak','ontime_streak','missions_approved','garden_full')"),
        CheckConstraint("threshold > 0"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    icon: Mapped[str] = mapped_column(String(16), nullable=False)
    rule_type: Mapped[str] = mapped_column(String(30), nullable=False)
    threshold: Mapped[int] = mapped_column(Integer, nullable=False)
    category: Mapped[str | None] = mapped_column(String(30))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))


class StudentBadge(Base):
    __tablename__ = "student_badges"
    __table_args__ = (
        UniqueConstraint("enrollment_id", "badge_id"),
        ForeignKeyConstraint(["enrollment_id", "academic_year_id"], ["student_enrollments.id", "student_enrollments.academic_year_id"], ondelete="RESTRICT"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    enrollment_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    academic_year_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    badge_id: Mapped[int] = mapped_column(ForeignKey("badge_definitions.id", ondelete="RESTRICT"), nullable=False)
    earned_on: Mapped[date] = mapped_column(Date, nullable=False, server_default=text("CURRENT_DATE"))


class StudentGarden(Base):
    __tablename__ = "student_garden"
    __table_args__ = (CheckConstraint("theme IN ('flower', 'tree', 'rocket')"),)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), primary_key=True)
    theme: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'flower'"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))


