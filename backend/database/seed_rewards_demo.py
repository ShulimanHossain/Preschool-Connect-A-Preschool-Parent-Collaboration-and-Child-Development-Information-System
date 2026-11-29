"""Seed script with demo data for Stars & Badges, Growth Garden, and Home-Learning Missions.

Usage:
    python -m backend.database.seed_rewards_demo
"""
from datetime import date, timedelta
from pathlib import Path

import psycopg
from sqlalchemy import select

from backend.app.api.features import notify_parents, target_parents
from backend.app.db import SessionLocal
from backend.app.model import (
    AcademicYear,
    Attendance,
    Authority,
    Class,
    HomeMission,
    MissionSubmission,
    Parent,
    Section,
    StarEvent,
    Student,
    StudentEnrollment,
    StudentGarden,
    Teacher,
    TeacherAssignment,
    User,
)
from backend.app.security import hash_password
from backend.app.service.rewards import evaluate_badges


def _get_or_create_user(db, user_code: str, email: str, role: str, password_hash: str) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            user_code=user_code,
            email=email,
            password_hash=password_hash,
            role=role,
            must_change_password=False,
            is_active=True,
        )
        db.add(user)
        db.flush()
    return user


def run_seed() -> None:
    db = SessionLocal()
    try:
        pw = hash_password("Demo1234!")
        admin_u = _get_or_create_user(db, "ADM-DEMO", "admin@preschool.local", "admin", pw)
        teacher_u = _get_or_create_user(db, "TCH-DEMO", "teacher@preschool.local", "teacher", pw)
        parent1_u = _get_or_create_user(db, "PAR-DEMO1", "parent1@preschool.local", "parent", pw)
        parent2_u = _get_or_create_user(db, "PAR-DEMO2", "parent2@preschool.local", "parent", pw)

        if db.scalar(select(Authority).where(Authority.user_id == admin_u.id)) is None:
            db.add(Authority(user_id=admin_u.id, full_name="Principal Farah", designation="Principal"))
        teacher = db.scalar(select(Teacher).where(Teacher.user_id == teacher_u.id))
        if teacher is None:
            teacher = Teacher(user_id=teacher_u.id, full_name="Ms. Ayesha", hire_date=date(2024, 1, 10))
            db.add(teacher)
        parent1 = db.scalar(select(Parent).where(Parent.user_id == parent1_u.id))
        if parent1 is None:
            parent1 = Parent(user_id=parent1_u.id, full_name="Sara Rahman", phone="01700000011")
            db.add(parent1)
        parent2 = db.scalar(select(Parent).where(Parent.user_id == parent2_u.id))
        if parent2 is None:
            parent2 = Parent(user_id=parent2_u.id, full_name="Tariq Islam", phone="01700000022")
            db.add(parent2)
        db.flush()

        year = db.scalar(select(AcademicYear).where(AcademicYear.status == "active"))
        if year is None:
            year = AcademicYear(
                year_name="2026-Demo",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 12, 31),
                status="active",
            )
            db.add(year)
            db.flush()

        klass = db.scalar(select(Class).where(Class.academic_year_id == year.id, Class.class_name == "Nursery"))
        if klass is None:
            klass = Class(academic_year_id=year.id, class_name="Nursery", description="Ages 3-4")
            db.add(klass)
            db.flush()

        section = db.scalar(
            select(Section).where(
                Section.academic_year_id == year.id,
                Section.class_id == klass.id,
                Section.section_name == "Sunflower",
            )
        )
        if section is None:
            section = Section(academic_year_id=year.id, class_id=klass.id, section_name="Sunflower", capacity=15)
            db.add(section)
            db.flush()

        if db.scalar(
            select(TeacherAssignment).where(
                TeacherAssignment.teacher_id == teacher.id,
                TeacherAssignment.section_id == section.id,
                TeacherAssignment.ended_at.is_(None),
            )
        ) is None:
            db.add(TeacherAssignment(teacher_id=teacher.id, section_id=section.id, assigned_by_user_id=admin_u.id))

        students_spec = [
            (parent1.id, "Amina Rahman", "flower"),
            (parent1.id, "Zayan Rahman", "rocket"),
            (parent2.id, "Nadia Islam", "tree"),
        ]
        enrollments = []
        for pid, name, theme in students_spec:
            st = db.scalar(select(Student).where(Student.parent_id == pid, Student.full_name == name))
            if st is None:
                st = Student(parent_id=pid, full_name=name, admission_date=date(2026, 1, 5))
                db.add(st)
                db.flush()
            if db.get(StudentGarden, st.id) is None:
                db.add(StudentGarden(student_id=st.id, theme=theme))
            enr = db.scalar(
                select(StudentEnrollment).where(
                    StudentEnrollment.student_id == st.id,
                    StudentEnrollment.academic_year_id == year.id,
                )
            )
            if enr is None:
                enr = StudentEnrollment(student_id=st.id, academic_year_id=year.id, section_id=section.id)
                db.add(enr)
                db.flush()
            enrollments.append(enr)

        today = date.today()
        last_month = (today.replace(day=1) - timedelta(days=1))

        # Only seed stars/attendance/missions if none exist yet for the first enrollment
        if db.scalar(select(StarEvent.id).where(StarEvent.enrollment_id == enrollments[0].id)) is None:
            # Amina: 9 stars this month (Small plant) + 16 last month (Blooming in collection)
            for cat, pts, dt in [
                ("kindness", 3, today),
                ("sharing", 3, today - timedelta(days=1)),
                ("listening", 3, today - timedelta(days=2)),
                ("effort", 3, last_month),
                ("kindness", 3, last_month - timedelta(days=1)),
                ("tidy_up", 3, last_month - timedelta(days=2)),
                ("teamwork", 3, last_month - timedelta(days=3)),
                ("good_behavior", 3, last_month - timedelta(days=4)),
                ("sharing", 1, last_month - timedelta(days=5)),
            ]:
                db.add(StarEvent(
                    enrollment_id=enrollments[0].id, academic_year_id=year.id, section_id=section.id,
                    category=cat, points=pts, note="Demo star", awarded_on=dt,
                    source="teacher", awarded_by_user_id=teacher_u.id,
                ))
            # Zayan: 4 stars this month (Sprout)
            db.add(StarEvent(
                enrollment_id=enrollments[1].id, academic_year_id=year.id, section_id=section.id,
                category="kindness", points=2, note="Shared crayons", awarded_on=today,
                source="teacher", awarded_by_user_id=teacher_u.id,
            ))
            db.add(StarEvent(
                enrollment_id=enrollments[1].id, academic_year_id=year.id, section_id=section.id,
                category="tidy_up", points=2, note="Helped tidy blocks", awarded_on=today - timedelta(days=1),
                source="teacher", awarded_by_user_id=teacher_u.id,
            ))

            # 6 consecutive present days for Amina -> streak_5 badge
            for offset in range(1, 7):
                att_date = today - timedelta(days=offset)
                if db.scalar(select(Attendance.id).where(Attendance.enrollment_id == enrollments[0].id, Attendance.attendance_date == att_date)) is None:
                    db.add(Attendance(
                        enrollment_id=enrollments[0].id, academic_year_id=year.id, section_id=section.id,
                        attendance_date=att_date, status="present", recorded_by_user_id=teacher_u.id,
                    ))

            # Home missions
            m1 = HomeMission(
                section_id=section.id, academic_year_id=year.id,
                title="Find 3 red things at home",
                instructions="Look around your home together and name 3 red objects!",
                star_reward=2, start_date=today - timedelta(days=2), due_date=today + timedelta(days=5),
                requires_review=True, created_by_user_id=teacher_u.id,
            )
            m2 = HomeMission(
                section_id=section.id, academic_year_id=year.id,
                title="Count 5 spoons together",
                instructions="Count 5 spoons while helping set the table.",
                star_reward=2, start_date=today - timedelta(days=1), due_date=today + timedelta(days=6),
                requires_review=True, created_by_user_id=teacher_u.id,
            )
            db.add_all([m1, m2])
            db.flush()
            notify_parents(db, "mission", m1.id, target_parents(db, "section", section.id))
            notify_parents(db, "mission", m2.id, target_parents(db, "section", section.id))

            db.add(MissionSubmission(
                mission_id=m1.id, enrollment_id=enrollments[0].id, status="done",
                parent_note="Found a red apple, red cup, and red ball!",
            ))

        db.flush()
        for enr in enrollments:
            evaluate_badges(db, enr.id)
        db.commit()
        print("Demo rewards data seeded successfully.")
        print("Demo logins (password: Demo1234!):")
        print("  Admin:   admin@preschool.local")
        print("  Teacher: teacher@preschool.local")
        print("  Parent1: parent1@preschool.local")
        print("  Parent2: parent2@preschool.local")
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
