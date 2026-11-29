"""Shared role and ownership access helpers for new reward/mission services."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.model import Parent, Section, Student, StudentEnrollment, Teacher, TeacherAssignment, User


def teacher_profile_id(db: Session, user: User) -> int:
    """Return the Teacher profile id for the given user or raise 403."""
    row = db.scalar(select(Teacher).where(Teacher.user_id == user.id))
    if row is None:
        raise HTTPException(403, "Teacher profile not found")
    return row.id


def parent_profile_id(db: Session, user: User) -> int:
    """Return the Parent profile id for the given user or raise 403."""
    row = db.scalar(select(Parent).where(Parent.user_id == user.id))
    if row is None:
        raise HTTPException(403, "Parent profile not found")
    return row.id


def require_section_access(db: Session, user: User, section_id: int) -> Section:
    """Verify the section exists and the user (admin or assigned teacher) can access it."""
    section = db.get(Section, section_id)
    if section is None:
        raise HTTPException(404, "Section not found")
    if user.role == "admin":
        return section
    if user.role != "teacher":
        raise HTTPException(403, "Only teachers and admins can access this section")
    tid = teacher_profile_id(db, user)
    assigned = db.scalar(
        select(TeacherAssignment.id).where(
            TeacherAssignment.teacher_id == tid,
            TeacherAssignment.section_id == section_id,
            TeacherAssignment.ended_at.is_(None),
        )
    )
    if assigned is None:
        raise HTTPException(403, "You are not assigned to this section")
    return section


def require_child_access(db: Session, user: User, student_id: int) -> Student:
    """Verify the student exists and the user (admin, owning parent, or assigned teacher) can access them."""
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(404, "Student not found")
    if user.role == "admin":
        return student
    if user.role == "parent":
        pid = parent_profile_id(db, user)
        if student.parent_id != pid:
            raise HTTPException(403, "You do not have access to this child")
        return student
    if user.role == "teacher":
        tid = teacher_profile_id(db, user)
        enrolled = db.scalar(
            select(StudentEnrollment.id)
            .join(TeacherAssignment, TeacherAssignment.section_id == StudentEnrollment.section_id)
            .where(
                StudentEnrollment.student_id == student_id,
                StudentEnrollment.status == "active",
                TeacherAssignment.teacher_id == tid,
                TeacherAssignment.ended_at.is_(None),
            )
        )
        if enrolled is None:
            raise HTTPException(403, "This student is not in your assigned section")
        return student
    raise HTTPException(403, "This account cannot access student records")
