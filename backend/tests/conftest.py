"""Pytest fixtures and test database setup for Preschool Connect."""
import os
from datetime import date
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

# Configure test environment before importing application modules.
os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_PORT", "5432")
os.environ.setdefault("DB_NAME", "preschool_test_db")
os.environ.setdefault("DB_USER", "postgres")
os.environ.setdefault("DB_PASSWORD", "postgres")
os.environ.setdefault("JWT_SECRET", "test-secret-key-for-pytest-only-32bytes")

from backend.app.db import SessionLocal
from backend.app.main import app
from backend.app.model import (
    AcademicYear,
    Authority,
    Class,
    Parent,
    Section,
    Student,
    StudentEnrollment,
    Teacher,
    TeacherAssignment,
    User,
)
from backend.app.security import create_token, hash_password

ROOT_DIR = Path(__file__).resolve().parents[2]
DATABASE_SQL = ROOT_DIR / "backend" / "database" / "database.sql"


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    """Create a fresh test database from database.sql once per test session."""
    db_name = os.environ["DB_NAME"]
    conn_kwargs = {
        "host": os.environ["DB_HOST"],
        "port": int(os.environ["DB_PORT"]),
        "user": os.environ["DB_USER"],
        "password": os.environ["DB_PASSWORD"],
    }
    with psycopg.connect(dbname="postgres", autocommit=True, **conn_kwargs) as conn:
        exists = conn.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (db_name,)
        ).fetchone()
        if not exists:
            conn.execute(f'CREATE DATABASE "{db_name}"')

    sql = DATABASE_SQL.read_text(encoding="utf-8")
    with psycopg.connect(dbname=db_name, autocommit=True, **conn_kwargs) as conn:
        conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        conn.execute(sql)


@pytest.fixture()
def db():
    """Yield a clean database session per test, truncating data tables before each run."""
    session = SessionLocal()
    try:
        session.execute(
            text(
                "TRUNCATE TABLE "
                "notifications, meetings, announcements, curriculum_documents, "
                "daily_activity_reports, attendance_audit, attendance, "
                "star_events, mission_submissions, home_missions, "
                "student_badges, student_garden, "
                "teacher_assignments, enrollment_section_history, student_enrollments, "
                "sections, classes, academic_years, students, authorities, teachers, parents, users "
                "RESTART IDENTITY CASCADE"
            )
        )
        session.commit()
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture()
def client(db):
    """FastAPI TestClient backed by the test database."""
    return TestClient(app)


def auth_headers(user: User) -> dict[str, str]:
    token, _ = create_token(user.id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def seed_data(db):
    """Create standard test entities: admin, 2 teachers, 2 parents, year, class, 2 sections, 3 students."""
    pw = hash_password("Secret123!")

    admin_user = User(
        user_code="ADM-001", email="admin@test.local", password_hash=pw,
        role="admin", must_change_password=False, is_active=True,
    )
    teacher_user = User(
        user_code="TCH-001", email="teacher1@test.local", password_hash=pw,
        role="teacher", must_change_password=False, is_active=True,
    )
    other_teacher_user = User(
        user_code="TCH-002", email="teacher2@test.local", password_hash=pw,
        role="teacher", must_change_password=False, is_active=True,
    )
    parent1_user = User(
        user_code="PAR-001", email="parent1@test.local", password_hash=pw,
        role="parent", must_change_password=False, is_active=True,
    )
    parent2_user = User(
        user_code="PAR-002", email="parent2@test.local", password_hash=pw,
        role="parent", must_change_password=False, is_active=True,
    )
    db.add_all([admin_user, teacher_user, other_teacher_user, parent1_user, parent2_user])
    db.flush()

    admin_profile = Authority(user_id=admin_user.id, full_name="Principal Test", designation="Principal")
    teacher1 = Teacher(user_id=teacher_user.id, full_name="Ms. Ayesha", hire_date=date(2024, 1, 10))
    teacher2 = Teacher(user_id=other_teacher_user.id, full_name="Mr. Karim", hire_date=date(2024, 2, 1))
    parent1 = Parent(user_id=parent1_user.id, full_name="Parent One", phone="01700000001")
    parent2 = Parent(user_id=parent2_user.id, full_name="Parent Two", phone="01700000002")
    db.add_all([admin_profile, teacher1, teacher2, parent1, parent2])
    db.flush()

    year = AcademicYear(
        year_name="2026", start_date=date(2026, 1, 1), end_date=date(2026, 12, 31), status="active"
    )
    db.add(year)
    db.flush()

    klass = Class(academic_year_id=year.id, class_name="Nursery", description="Ages 3-4")
    db.add(klass)
    db.flush()

    section1 = Section(academic_year_id=year.id, class_id=klass.id, section_name="Sunflower", capacity=15)
    section2 = Section(academic_year_id=year.id, class_id=klass.id, section_name="Daisy", capacity=15)
    db.add_all([section1, section2])
    db.flush()

    db.add(TeacherAssignment(teacher_id=teacher1.id, section_id=section1.id, assigned_by_user_id=admin_user.id))
    db.add(TeacherAssignment(teacher_id=teacher2.id, section_id=section2.id, assigned_by_user_id=admin_user.id))

    student1 = Student(parent_id=parent1.id, full_name="Amina Rahman", admission_date=date(2026, 1, 5))
    student2 = Student(parent_id=parent1.id, full_name="Zayan Rahman", admission_date=date(2026, 1, 5))
    student3 = Student(parent_id=parent2.id, full_name="Nadia Islam", admission_date=date(2026, 1, 6))
    db.add_all([student1, student2, student3])
    db.flush()

    enrollment1 = StudentEnrollment(student_id=student1.id, academic_year_id=year.id, section_id=section1.id)
    enrollment2 = StudentEnrollment(student_id=student2.id, academic_year_id=year.id, section_id=section1.id)
    enrollment3 = StudentEnrollment(student_id=student3.id, academic_year_id=year.id, section_id=section2.id)
    db.add_all([enrollment1, enrollment2, enrollment3])
    db.commit()

    return {
        "admin_user": admin_user,
        "teacher_user": teacher_user,
        "other_teacher_user": other_teacher_user,
        "parent1_user": parent1_user,
        "parent2_user": parent2_user,
        "teacher1": teacher1,
        "teacher2": teacher2,
        "parent1": parent1,
        "parent2": parent2,
        "year": year,
        "klass": klass,
        "section1": section1,
        "section2": section2,
        "student1": student1,
        "student2": student2,
        "student3": student3,
        "enrollment1": enrollment1,
        "enrollment2": enrollment2,
        "enrollment3": enrollment3,
    }
