"""API endpoints for Home-Learning Missions and parent submissions."""
from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from backend.app.api.features import notify_parents, target_parents
from backend.app.dependencies import CurrentUser, Db
from backend.app.model import (
    HomeMission,
    MissionSubmission,
    StarEvent,
    Student,
    StudentEnrollment,
    TeacherAssignment,
)
from backend.app.service.access import (
    parent_profile_id,
    require_child_access,
    require_section_access,
    teacher_profile_id,
)
from backend.app.service.rewards import evaluate_badges

router = APIRouter(tags=["missions"])


class MissionCreateInput(BaseModel):
    section_id: int = Field(gt=0)
    title: str = Field(min_length=1, max_length=150)
    instructions: str = Field(min_length=1)
    star_reward: int = Field(default=2, ge=1, le=3)
    start_date: date
    due_date: date
    requires_review: bool = True


class MissionUpdateInput(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    instructions: str = Field(min_length=1)
    star_reward: int = Field(default=2, ge=1, le=3)
    start_date: date
    due_date: date
    requires_review: bool = True


class MissionSubmitInput(BaseModel):
    student_id: int = Field(gt=0)
    parent_note: str | None = Field(default=None, max_length=500)


class MissionReviewInput(BaseModel):
    decision: Literal["approved", "redo"]
    feedback: str | None = Field(default=None, max_length=255)


def _approve_submission(db: Db, mission: HomeMission, sub: MissionSubmission, reviewer_user_id: int) -> None:
    """Mark submission approved, create at most one star event, and evaluate badges."""
    sub.status = "approved"
    sub.reviewed_by_user_id = reviewer_user_id
    sub.reviewed_at = datetime.now(timezone.utc)
    db.flush()

    existing_star = db.scalar(
        select(StarEvent.id).where(StarEvent.mission_submission_id == sub.id)
    )
    if existing_star is None:
        db.add(
            StarEvent(
                enrollment_id=sub.enrollment_id,
                academic_year_id=mission.academic_year_id,
                section_id=mission.section_id,
                category="home_mission",
                points=mission.star_reward,
                note=f"Mission: {mission.title}"[:255],
                awarded_on=date.today(),
                source="mission",
                mission_submission_id=sub.id,
                awarded_by_user_id=reviewer_user_id,
            )
        )
        db.flush()
    evaluate_badges(db, sub.enrollment_id)


@router.post("/missions", status_code=201)
def create_mission(data: MissionCreateInput, user: CurrentUser, db: Db):
    section = require_section_access(db, user, data.section_id)
    if data.due_date < data.start_date:
        raise HTTPException(422, "Due date must be on or after start date")

    mission = HomeMission(
        section_id=section.id,
        academic_year_id=section.academic_year_id,
        title=data.title.strip(),
        instructions=data.instructions.strip(),
        star_reward=data.star_reward,
        start_date=data.start_date,
        due_date=data.due_date,
        requires_review=data.requires_review,
        created_by_user_id=user.id,
    )
    db.add(mission)
    db.flush()
    notify_parents(db, "mission", mission.id, target_parents(db, "section", section.id))
    db.commit()
    db.refresh(mission)
    return mission


@router.get("/missions")
def list_missions(
    user: CurrentUser,
    db: Db,
    status: str | None = None,
    section_id: int | None = None,
    student_id: int | None = None,
):
    if user.role == "parent":
        if student_id is not None:
            require_child_access(db, user, student_id)
        pid = parent_profile_id(db, user)
        eq = (
            select(StudentEnrollment, Student)
            .join(Student, Student.id == StudentEnrollment.student_id)
            .where(
                Student.parent_id == pid,
                StudentEnrollment.status == "active",
                Student.is_active.is_(True),
            )
        )
        if student_id is not None:
            eq = eq.where(Student.id == student_id)
        enrollments = db.execute(eq.order_by(Student.full_name)).all()
        if not enrollments:
            return []

        sec_ids = {e.section_id for e, _ in enrollments}
        mq = select(HomeMission).where(HomeMission.section_id.in_(sec_ids))
        if status is not None:
            mq = mq.where(HomeMission.status == status)
        if section_id is not None:
            mq = mq.where(HomeMission.section_id == section_id)
        missions = db.scalars(mq.order_by(HomeMission.due_date.desc(), HomeMission.id.desc())).all()

        eids = [e.id for e, _ in enrollments]
        subs = {
            (s.mission_id, s.enrollment_id): s
            for s in db.scalars(
                select(MissionSubmission).where(MissionSubmission.enrollment_id.in_(eids))
            ).all()
        }

        items = []
        for m in missions:
            for e, st in enrollments:
                if e.section_id != m.section_id:
                    continue
                sub = subs.get((m.id, e.id))
                items.append(
                    {
                        "id": m.id,
                        "section_id": m.section_id,
                        "academic_year_id": m.academic_year_id,
                        "title": m.title,
                        "instructions": m.instructions,
                        "star_reward": m.star_reward,
                        "start_date": m.start_date,
                        "due_date": m.due_date,
                        "requires_review": m.requires_review,
                        "status": m.status,
                        "student_id": st.id,
                        "student_name": st.full_name,
                        "enrollment_id": e.id,
                        "submission_id": sub.id if sub else None,
                        "submission_status": sub.status if sub else "not_done",
                        "parent_note": sub.parent_note if sub else None,
                        "teacher_feedback": sub.teacher_feedback if sub else None,
                        "submitted_at": sub.submitted_at if sub else None,
                        "reviewed_at": sub.reviewed_at if sub else None,
                    }
                )
        return items

    if user.role == "teacher":
        tid = teacher_profile_id(db, user)
        if section_id is not None:
            require_section_access(db, user, section_id)
        assigned = select(TeacherAssignment.section_id).where(
            TeacherAssignment.teacher_id == tid,
            TeacherAssignment.ended_at.is_(None),
        )
        mq = select(HomeMission).where(HomeMission.section_id.in_(assigned))
    elif user.role == "admin":
        mq = select(HomeMission)
    else:
        raise HTTPException(403, "Missions are unavailable to this account")

    if status is not None:
        mq = mq.where(HomeMission.status == status)
    if section_id is not None:
        mq = mq.where(HomeMission.section_id == section_id)
    return db.scalars(mq.order_by(HomeMission.due_date.desc(), HomeMission.id.desc())).all()


@router.put("/missions/{mission_id}")
def update_mission(mission_id: int, data: MissionUpdateInput, user: CurrentUser, db: Db):
    mission = db.get(HomeMission, mission_id)
    if mission is None:
        raise HTTPException(404, "Mission not found")
    if user.role != "admin" and mission.created_by_user_id != user.id:
        raise HTTPException(403, "Only the mission creator or an admin can edit this mission")
    if data.due_date < data.start_date:
        raise HTTPException(422, "Due date must be on or after start date")

    mission.title = data.title.strip()
    mission.instructions = data.instructions.strip()
    mission.star_reward = data.star_reward
    mission.start_date = data.start_date
    mission.due_date = data.due_date
    mission.requires_review = data.requires_review
    mission.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(mission)
    return mission


@router.post("/missions/{mission_id}/close")
def close_mission(mission_id: int, user: CurrentUser, db: Db):
    mission = db.get(HomeMission, mission_id)
    if mission is None:
        raise HTTPException(404, "Mission not found")
    if user.role != "admin" and mission.created_by_user_id != user.id:
        raise HTTPException(403, "Only the mission creator or an admin can close this mission")
    mission.status = "closed"
    mission.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(mission)
    return mission


@router.get("/missions/{mission_id}/submissions")
def list_mission_submissions(mission_id: int, user: CurrentUser, db: Db):
    mission = db.get(HomeMission, mission_id)
    if mission is None:
        raise HTTPException(404, "Mission not found")
    require_section_access(db, user, mission.section_id)

    rows = db.execute(
        select(StudentEnrollment, Student, MissionSubmission)
        .join(Student, Student.id == StudentEnrollment.student_id)
        .outerjoin(
            MissionSubmission,
            (MissionSubmission.enrollment_id == StudentEnrollment.id)
            & (MissionSubmission.mission_id == mission_id),
        )
        .where(
            StudentEnrollment.section_id == mission.section_id,
            StudentEnrollment.status == "active",
            Student.is_active.is_(True),
        )
        .order_by(Student.full_name)
    ).all()

    return [
        {
            "enrollment_id": e.id,
            "student_id": s.id,
            "student_name": s.full_name,
            "submission_id": sub.id if sub else None,
            "status": sub.status if sub else "not_done",
            "parent_note": sub.parent_note if sub else None,
            "submitted_at": sub.submitted_at if sub else None,
            "teacher_feedback": sub.teacher_feedback if sub else None,
            "reviewed_at": sub.reviewed_at if sub else None,
        }
        for e, s, sub in rows
    ]


@router.post("/missions/{mission_id}/submissions")
def submit_mission(mission_id: int, data: MissionSubmitInput, user: CurrentUser, db: Db):
    if user.role != "parent":
        raise HTTPException(403, "Only parents can submit home-learning missions")
    require_child_access(db, user, data.student_id)

    mission = db.get(HomeMission, mission_id)
    if mission is None:
        raise HTTPException(404, "Mission not found")
    if mission.status != "active":
        raise HTTPException(422, "This mission is closed")

    enrollment = db.scalar(
        select(StudentEnrollment).where(
            StudentEnrollment.student_id == data.student_id,
            StudentEnrollment.section_id == mission.section_id,
            StudentEnrollment.status == "active",
        )
    )
    if enrollment is None:
        raise HTTPException(422, "Child is not actively enrolled in this mission's section")

    note = data.parent_note.strip() if data.parent_note and data.parent_note.strip() else None
    sub = db.scalar(
        select(MissionSubmission).where(
            MissionSubmission.mission_id == mission.id,
            MissionSubmission.enrollment_id == enrollment.id,
        )
    )

    if sub is not None and sub.status in {"done", "approved"}:
        raise HTTPException(409, "Mission has already been submitted")

    if sub is None:
        sub = MissionSubmission(
            mission_id=mission.id,
            enrollment_id=enrollment.id,
            status="done",
            parent_note=note,
        )
        db.add(sub)
        db.flush()
    else:
        sub.status = "done"
        sub.parent_note = note
        sub.submitted_at = datetime.now(timezone.utc)

    if not mission.requires_review:
        _approve_submission(db, mission, sub, mission.created_by_user_id)

    db.commit()
    db.refresh(sub)
    return sub


@router.put("/mission-submissions/{submission_id}/review")
def review_mission_submission(
    submission_id: int,
    data: MissionReviewInput,
    user: CurrentUser,
    db: Db,
):
    sub = db.get(MissionSubmission, submission_id)
    if sub is None:
        raise HTTPException(404, "Mission submission not found")
    mission = db.get(HomeMission, sub.mission_id)
    if mission is None:
        raise HTTPException(404, "Mission not found")
    require_section_access(db, user, mission.section_id)

    sub.teacher_feedback = (
        data.feedback.strip() if data.feedback and data.feedback.strip() else None
    )

    if data.decision == "approved":
        _approve_submission(db, mission, sub, user.id)
    else:
        sub.status = "redo"
        sub.reviewed_by_user_id = user.id
        sub.reviewed_at = datetime.now(timezone.utc)

    enrollment = db.get(StudentEnrollment, sub.enrollment_id)
    if enrollment is not None:
        student = db.get(Student, enrollment.student_id)
        if student is not None:
            notify_parents(db, "mission", mission.id, [student.parent_id], refresh=True)

    db.commit()
    db.refresh(sub)
    return sub
