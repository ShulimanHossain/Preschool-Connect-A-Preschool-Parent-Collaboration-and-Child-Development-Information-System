"""API endpoints for stars, badges, and the growth garden."""
from datetime import date, datetime, timezone
import re

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import extract, func, select

from backend.app.dependencies import AdminUser, CurrentUser, Db
from backend.app.model import (
    BadgeDefinition,
    Class,
    HomeMission,
    MissionSubmission,
    Section,
    StarEvent,
    Student,
    StudentBadge,
    StudentEnrollment,
    StudentGarden,
    TeacherAssignment,
    User,
)
from backend.app.schemas.rewards import (
    BadgeDefinitionRead,
    GardenThemeInput,
    StarAwardBulkInput,
    StarCategoryRead,
    StarEventRead,
    StarVoidInput,
)
from backend.app.service.access import (
    parent_profile_id,
    require_child_access,
    require_section_access,
    teacher_profile_id,
)
from backend.app.service.rewards import (
    award_stars,
    compute_garden_stage,
    compute_streaks,
    void_star,
)
from backend.app.service.rewards_config import (
    DAILY_TEACHER_STAR_CAP,
    GARDEN_STAGE_NAMES,
    GARDEN_THRESHOLDS,
    STAR_CATEGORIES,
)

router = APIRouter(tags=["rewards"])

_CATEGORY_MAP = {c["code"]: c for c in STAR_CATEGORIES}
_MONTH_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


def _active_or_latest_enrollment(db: Db, student_id: int) -> StudentEnrollment | None:
    row = db.scalar(
        select(StudentEnrollment)
        .where(StudentEnrollment.student_id == student_id, StudentEnrollment.status == "active")
        .order_by(StudentEnrollment.id.desc())
    )
    if row is not None:
        return row
    return db.scalar(
        select(StudentEnrollment)
        .where(StudentEnrollment.student_id == student_id)
        .order_by(StudentEnrollment.id.desc())
    )


def _student_theme(db: Db, student_id: int) -> str:
    garden = db.get(StudentGarden, student_id)
    return garden.theme if garden else "flower"


def _month_stars(db: Db, student_id: int, year: int, month: int) -> int:
    enrollment_ids = select(StudentEnrollment.id).where(StudentEnrollment.student_id == student_id)
    total = db.scalar(
        select(func.coalesce(func.sum(StarEvent.points), 0)).where(
            StarEvent.enrollment_id.in_(enrollment_ids),
            StarEvent.voided_at.is_(None),
            extract("year", StarEvent.awarded_on) == year,
            extract("month", StarEvent.awarded_on) == month,
        )
    )
    return int(total or 0)


@router.get("/rewards/categories", response_model=list[StarCategoryRead])
def list_star_categories(user: CurrentUser):
    return STAR_CATEGORIES


@router.post("/rewards/stars", response_model=list[StarEventRead], status_code=201)
def create_stars(data: StarAwardBulkInput, user: CurrentUser, db: Db):
    return award_stars(db, user, data.section_id, data.awards)


@router.delete("/rewards/stars/{star_id}", response_model=StarEventRead)
def delete_star(star_id: int, data: StarVoidInput, user: CurrentUser, db: Db):
    return void_star(db, user, star_id, data.reason)


@router.get("/rewards/stars")
def list_stars(
    user: CurrentUser,
    db: Db,
    student_id: int | None = None,
    section_id: int | None = None,
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    include_voided: bool = False,
):
    if student_id is not None:
        require_child_access(db, user, student_id)
    if section_id is not None and user.role in ("teacher", "admin"):
        require_section_access(db, user, section_id)

    q = (
        select(StarEvent, Student, User)
        .join(StudentEnrollment, StudentEnrollment.id == StarEvent.enrollment_id)
        .join(Student, Student.id == StudentEnrollment.student_id)
        .join(User, User.id == StarEvent.awarded_by_user_id)
    )

    if user.role == "parent":
        pid = parent_profile_id(db, user)
        q = q.where(Student.parent_id == pid)
    elif user.role == "teacher":
        tid = teacher_profile_id(db, user)
        assigned_sections = select(TeacherAssignment.section_id).where(
            TeacherAssignment.teacher_id == tid,
            TeacherAssignment.ended_at.is_(None),
        )
        q = q.where(StarEvent.section_id.in_(assigned_sections))
    elif user.role != "admin":
        raise HTTPException(403, "Rewards are unavailable to this account")

    if student_id is not None:
        q = q.where(Student.id == student_id)
    if section_id is not None:
        q = q.where(StarEvent.section_id == section_id)
    if from_date is not None:
        q = q.where(StarEvent.awarded_on >= from_date)
    if to_date is not None:
        q = q.where(StarEvent.awarded_on <= to_date)
    if not include_voided:
        q = q.where(StarEvent.voided_at.is_(None))

    rows = db.execute(q.order_by(StarEvent.awarded_on.desc(), StarEvent.id.desc())).all()
    result = []
    for star, student, awarder in rows:
        cat = _CATEGORY_MAP.get(star.category, {"label": star.category, "icon": "⭐"})
        result.append(
            {
                "id": star.id,
                "enrollment_id": star.enrollment_id,
                "academic_year_id": star.academic_year_id,
                "section_id": star.section_id,
                "student_id": student.id,
                "student_name": student.full_name,
                "category": star.category,
                "category_label": cat["label"],
                "category_icon": cat["icon"],
                "points": star.points,
                "note": star.note,
                "awarded_on": star.awarded_on,
                "source": star.source,
                "mission_submission_id": star.mission_submission_id,
                "awarded_by_user_id": star.awarded_by_user_id,
                "awarded_by_code": awarder.user_code,
                "voided_at": star.voided_at,
                "voided_by_user_id": star.voided_by_user_id,
                "void_reason": star.void_reason,
                "created_at": star.created_at,
            }
        )
    return result


@router.get("/rewards/sections/{section_id}/overview")
def section_rewards_overview(section_id: int, user: CurrentUser, db: Db):
    require_section_access(db, user, section_id)
    today = date.today()
    roster = db.execute(
        select(StudentEnrollment, Student)
        .join(Student, Student.id == StudentEnrollment.student_id)
        .where(
            StudentEnrollment.section_id == section_id,
            StudentEnrollment.status == "active",
            Student.is_active.is_(True),
        )
        .order_by(Student.full_name)
    ).all()

    eids = [e.id for e, _ in roster]
    today_map: dict[int, int] = {}
    month_map: dict[int, int] = {}
    year_map: dict[int, int] = {}

    if eids:
        for eid, total in db.execute(
            select(StarEvent.enrollment_id, func.coalesce(func.sum(StarEvent.points), 0))
            .where(
                StarEvent.enrollment_id.in_(eids),
                StarEvent.awarded_on == today,
                StarEvent.source == "teacher",
                StarEvent.voided_at.is_(None),
            )
            .group_by(StarEvent.enrollment_id)
        ).all():
            today_map[eid] = int(total)

        for eid, total in db.execute(
            select(StarEvent.enrollment_id, func.coalesce(func.sum(StarEvent.points), 0))
            .where(
                StarEvent.enrollment_id.in_(eids),
                StarEvent.voided_at.is_(None),
                extract("year", StarEvent.awarded_on) == today.year,
                extract("month", StarEvent.awarded_on) == today.month,
            )
            .group_by(StarEvent.enrollment_id)
        ).all():
            month_map[eid] = int(total)

        for eid, total in db.execute(
            select(StarEvent.enrollment_id, func.coalesce(func.sum(StarEvent.points), 0))
            .where(
                StarEvent.enrollment_id.in_(eids),
                StarEvent.voided_at.is_(None),
            )
            .group_by(StarEvent.enrollment_id)
        ).all():
            year_map[eid] = int(total)

    return {
        "section_id": section_id,
        "daily_cap": DAILY_TEACHER_STAR_CAP,
        "students": [
            {
                "enrollment_id": e.id,
                "student_id": s.id,
                "student_name": s.full_name,
                "stars_today": today_map.get(e.id, 0),
                "stars_this_month": month_map.get(e.id, 0),
                "stars_this_year": year_map.get(e.id, 0),
            }
            for e, s in roster
        ],
    }


@router.get("/rewards/overview")
def admin_rewards_overview(user: AdminUser, db: Db):
    """Read-only per-section rewards overview for administrators (no child rankings)."""
    today = date.today()
    sections = db.execute(
        select(Section, Class)
        .join(Class, Class.id == Section.class_id)
        .order_by(Class.class_name, Section.section_name)
    ).all()

    star_rows = dict(
        db.execute(
            select(StarEvent.section_id, func.coalesce(func.sum(StarEvent.points), 0))
            .where(
                StarEvent.voided_at.is_(None),
                extract("year", StarEvent.awarded_on) == today.year,
                extract("month", StarEvent.awarded_on) == today.month,
            )
            .group_by(StarEvent.section_id)
        ).all()
    )
    badge_rows = dict(
        db.execute(
            select(StudentEnrollment.section_id, func.count(StudentBadge.id))
            .join(StudentEnrollment, StudentEnrollment.id == StudentBadge.enrollment_id)
            .group_by(StudentEnrollment.section_id)
        ).all()
    )
    mission_assigned = dict(
        db.execute(
            select(HomeMission.section_id, func.count(HomeMission.id))
            .group_by(HomeMission.section_id)
        ).all()
    )
    mission_completed = dict(
        db.execute(
            select(HomeMission.section_id, func.count(MissionSubmission.id))
            .join(HomeMission, HomeMission.id == MissionSubmission.mission_id)
            .where(MissionSubmission.status == "approved")
            .group_by(HomeMission.section_id)
        ).all()
    )

    return [
        {
            "section_id": sec.id,
            "section_name": sec.section_name,
            "class_name": cls.class_name,
            "stars_this_month": int(star_rows.get(sec.id, 0)),
            "badges_earned": int(badge_rows.get(sec.id, 0)),
            "missions_assigned": int(mission_assigned.get(sec.id, 0)),
            "missions_completed": int(mission_completed.get(sec.id, 0)),
        }
        for sec, cls in sections
    ]


@router.get("/badges", response_model=list[BadgeDefinitionRead])
def list_badge_catalogue(user: CurrentUser, db: Db):
    return db.scalars(
        select(BadgeDefinition)
        .where(BadgeDefinition.is_active.is_(True))
        .order_by(BadgeDefinition.sort_order, BadgeDefinition.id)
    ).all()


@router.get("/rewards/students/{student_id}/badges")
def student_badges(student_id: int, user: CurrentUser, db: Db):
    require_child_access(db, user, student_id)
    enrollment = _active_or_latest_enrollment(db, student_id)
    all_badges = db.scalars(
        select(BadgeDefinition)
        .where(BadgeDefinition.is_active.is_(True))
        .order_by(BadgeDefinition.sort_order, BadgeDefinition.id)
    ).all()

    earned_map: dict[int, StudentBadge] = {}
    metrics: dict = {"total_stars": 0, "category_stars": {}, "attendance_streak": 0, "ontime_streak": 0, "missions_approved": 0, "garden_full": 0}
    if enrollment is not None:
        for sb in db.scalars(
            select(StudentBadge).where(StudentBadge.enrollment_id == enrollment.id)
        ).all():
            earned_map[sb.badge_id] = sb

        from backend.app.service.rewards import _enrollment_metrics

        metrics = _enrollment_metrics(
            db,
            enrollment.id,
            {"total_stars", "category_stars", "attendance_streak", "ontime_streak", "missions_approved", "garden_full"},
        )

    earned = []
    locked = []
    for b in all_badges:
        sb = earned_map.get(b.id)
        if sb is not None:
            earned.append(
                {
                    "id": b.id,
                    "code": b.code,
                    "name": b.name,
                    "description": b.description,
                    "icon": b.icon,
                    "rule_type": b.rule_type,
                    "threshold": b.threshold,
                    "category": b.category,
                    "earned_on": sb.earned_on,
                }
            )
        else:
            if b.rule_type == "category_stars":
                current = metrics.get("category_stars", {}).get(b.category or "", 0)
            else:
                current = int(metrics.get(b.rule_type, 0))
            locked.append(
                {
                    "id": b.id,
                    "code": b.code,
                    "name": b.name,
                    "description": b.description,
                    "icon": b.icon,
                    "rule_type": b.rule_type,
                    "threshold": b.threshold,
                    "category": b.category,
                    "current_value": min(current, b.threshold),
                    "remaining": max(0, b.threshold - current),
                }
            )

    return {"student_id": student_id, "earned": earned, "locked": locked}


@router.get("/rewards/students/{student_id}/summary")
def student_rewards_summary(student_id: int, user: CurrentUser, db: Db):
    student = require_child_access(db, user, student_id)
    today = date.today()
    enrollment_ids = select(StudentEnrollment.id).where(StudentEnrollment.student_id == student_id)
    total_all_time = int(
        db.scalar(
            select(func.coalesce(func.sum(StarEvent.points), 0)).where(
                StarEvent.enrollment_id.in_(enrollment_ids),
                StarEvent.voided_at.is_(None),
            )
        )
        or 0
    )

    enrollment = _active_or_latest_enrollment(db, student_id)
    total_this_year = 0
    by_category = []
    attendance_streak = 0
    ontime_streak = 0
    earned_badges = []
    open_missions_count = 0

    if enrollment is not None:
        total_this_year = int(
            db.scalar(
                select(func.coalesce(func.sum(StarEvent.points), 0)).where(
                    StarEvent.enrollment_id == enrollment.id,
                    StarEvent.voided_at.is_(None),
                )
            )
            or 0
        )
        cat_rows = db.execute(
            select(StarEvent.category, func.coalesce(func.sum(StarEvent.points), 0))
            .where(StarEvent.enrollment_id == enrollment.id, StarEvent.voided_at.is_(None))
            .group_by(StarEvent.category)
        ).all()
        for cat, pts in cat_rows:
            meta = _CATEGORY_MAP.get(cat, {"label": cat, "icon": "⭐"})
            by_category.append(
                {"category": cat, "label": meta["label"], "icon": meta["icon"], "points": int(pts)}
            )

        attendance_streak, ontime_streak = compute_streaks(db, enrollment.id)

        badge_rows = db.execute(
            select(StudentBadge, BadgeDefinition)
            .join(BadgeDefinition, BadgeDefinition.id == StudentBadge.badge_id)
            .where(StudentBadge.enrollment_id == enrollment.id)
            .order_by(StudentBadge.earned_on.desc(), StudentBadge.id.desc())
        ).all()
        earned_badges = [
            {
                "id": b.id,
                "code": b.code,
                "name": b.name,
                "description": b.description,
                "icon": b.icon,
                "earned_on": sb.earned_on,
            }
            for sb, b in badge_rows
        ]

        if enrollment.status == "active":
            approved_mission_ids = select(MissionSubmission.mission_id).where(
                MissionSubmission.enrollment_id == enrollment.id,
                MissionSubmission.status == "approved",
            )
            open_missions_count = int(
                db.scalar(
                    select(func.count(HomeMission.id)).where(
                        HomeMission.section_id == enrollment.section_id,
                        HomeMission.status == "active",
                        HomeMission.id.not_in(approved_mission_ids),
                    )
                )
                or 0
            )

    month_stars = _month_stars(db, student_id, today.year, today.month)
    stage, stage_name, next_threshold = compute_garden_stage(month_stars)

    return {
        "student_id": student.id,
        "student_name": student.full_name,
        "total_all_time": total_all_time,
        "total_this_year": total_this_year,
        "total_this_month": month_stars,
        "by_category": by_category,
        "attendance_streak": attendance_streak,
        "ontime_streak": ontime_streak,
        "badges": earned_badges,
        "latest_badge": earned_badges[0] if earned_badges else None,
        "garden": {
            "theme": _student_theme(db, student_id),
            "month": f"{today.year:04d}-{today.month:02d}",
            "stars": month_stars,
            "stage": stage,
            "stage_name": stage_name,
            "next_threshold": next_threshold,
        },
        "open_missions_count": open_missions_count,
    }


@router.get("/garden/students/{student_id}")
def get_student_garden(
    student_id: int,
    user: CurrentUser,
    db: Db,
    month: str | None = None,
):
    student = require_child_access(db, user, student_id)
    today = date.today()
    if month is None:
        year, mon = today.year, today.month
    else:
        m = _MONTH_RE.match(month)
        if not m:
            raise HTTPException(422, "Month must be in YYYY-MM format")
        year, mon = int(m.group(1)), int(m.group(2))

    stars = _month_stars(db, student_id, year, mon)
    stage, stage_name, next_threshold = compute_garden_stage(stars)
    return {
        "student_id": student.id,
        "student_name": student.full_name,
        "month": f"{year:04d}-{mon:02d}",
        "theme": _student_theme(db, student_id),
        "stars": stars,
        "stage": stage,
        "stage_name": stage_name,
        "next_threshold": next_threshold,
        "thresholds": GARDEN_THRESHOLDS,
        "stage_names": GARDEN_STAGE_NAMES,
    }


@router.get("/garden/students/{student_id}/history")
def get_student_garden_history(student_id: int, user: CurrentUser, db: Db):
    require_child_access(db, user, student_id)
    enrollment_ids = select(StudentEnrollment.id).where(StudentEnrollment.student_id == student_id)
    yr_col = extract("year", StarEvent.awarded_on).label("yr")
    mo_col = extract("month", StarEvent.awarded_on).label("mo")
    rows = db.execute(
        select(yr_col, mo_col, func.coalesce(func.sum(StarEvent.points), 0))
        .where(StarEvent.enrollment_id.in_(enrollment_ids), StarEvent.voided_at.is_(None))
        .group_by(yr_col, mo_col)
        .order_by(yr_col.desc(), mo_col.desc())
    ).all()
    theme = _student_theme(db, student_id)
    history = []
    for yr, mo, pts in rows:
        stars = int(pts)
        stage, stage_name, _ = compute_garden_stage(stars)
        history.append(
            {
                "month": f"{int(yr):04d}-{int(mo):02d}",
                "theme": theme,
                "stars": stars,
                "stage": stage,
                "stage_name": stage_name,
            }
        )
    return history


@router.put("/garden/students/{student_id}/theme")
def set_student_garden_theme(
    student_id: int,
    data: GardenThemeInput,
    user: CurrentUser,
    db: Db,
):
    if user.role != "parent":
        raise HTTPException(403, "Only parents can choose their child's garden theme")
    require_child_access(db, user, student_id)
    garden = db.get(StudentGarden, student_id)
    if garden is None:
        garden = StudentGarden(student_id=student_id, theme=data.theme)
        db.add(garden)
    else:
        garden.theme = data.theme
        garden.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"student_id": student_id, "theme": garden.theme}
