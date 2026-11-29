"""Business logic for stars, streaks, badges, and growth garden."""
from datetime import date, datetime, timezone

from fastapi import HTTPException
from sqlalchemy import extract, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.model import (
    Attendance,
    BadgeDefinition,
    MissionSubmission,
    Notification,
    StarEvent,
    Student,
    StudentBadge,
    StudentEnrollment,
    User,
)
from backend.app.schemas.rewards import StarAwardItem
from backend.app.service.access import require_section_access
from backend.app.service.rewards_config import (
    ATTENDANCE_STREAK_LIMIT,
    DAILY_TEACHER_STAR_CAP,
    GARDEN_STAGE_NAMES,
    GARDEN_THRESHOLDS,
    TEACHER_CATEGORY_CODES,
)


def compute_garden_stage(stars_count: int) -> tuple[int, str, int | None]:
    """Return (stage_index, stage_name, next_threshold) for a monthly star count."""
    stage = 0
    for idx, threshold in enumerate(GARDEN_THRESHOLDS):
        if stars_count >= threshold:
            stage = idx
    next_threshold = GARDEN_THRESHOLDS[stage + 1] if stage + 1 < len(GARDEN_THRESHOLDS) else None
    return stage, GARDEN_STAGE_NAMES[stage], next_threshold


def compute_streaks(db: Session, enrollment_id: int) -> tuple[int, int]:
    """Return (attendance_streak, ontime_streak) from recorded attendance days."""
    statuses = db.scalars(
        select(Attendance.status)
        .where(Attendance.enrollment_id == enrollment_id)
        .order_by(Attendance.attendance_date.desc())
        .limit(ATTENDANCE_STREAK_LIMIT)
    ).all()

    attendance_streak = 0
    for status in statuses:
        if status == "absent":
            break
        attendance_streak += 1

    ontime_streak = 0
    for status in statuses:
        if status != "present":
            break
        ontime_streak += 1

    return attendance_streak, ontime_streak


def _enrollment_metrics(db: Session, enrollment_id: int, needed_rules: set[str]) -> dict:
    """Compute only the badge metrics required by unearned badge definitions."""
    metrics: dict = {}

    if "total_stars" in needed_rules:
        metrics["total_stars"] = int(
            db.scalar(
                select(func.coalesce(func.sum(StarEvent.points), 0)).where(
                    StarEvent.enrollment_id == enrollment_id,
                    StarEvent.voided_at.is_(None),
                )
            )
            or 0
        )

    if "category_stars" in needed_rules:
        rows = db.execute(
            select(StarEvent.category, func.coalesce(func.sum(StarEvent.points), 0))
            .where(
                StarEvent.enrollment_id == enrollment_id,
                StarEvent.voided_at.is_(None),
            )
            .group_by(StarEvent.category)
        ).all()
        metrics["category_stars"] = {cat: int(total) for cat, total in rows}

    if "attendance_streak" in needed_rules or "ontime_streak" in needed_rules:
        att_streak, ontime_streak = compute_streaks(db, enrollment_id)
        metrics["attendance_streak"] = att_streak
        metrics["ontime_streak"] = ontime_streak

    if "missions_approved" in needed_rules:
        metrics["missions_approved"] = int(
            db.scalar(
                select(func.count(MissionSubmission.id)).where(
                    MissionSubmission.enrollment_id == enrollment_id,
                    MissionSubmission.status == "approved",
                )
            )
            or 0
        )

    if "garden_full" in needed_rules:
        monthly_totals = db.scalars(
            select(func.coalesce(func.sum(StarEvent.points), 0))
            .where(
                StarEvent.enrollment_id == enrollment_id,
                StarEvent.voided_at.is_(None),
            )
            .group_by(
                extract("year", StarEvent.awarded_on),
                extract("month", StarEvent.awarded_on),
            )
        ).all()
        full_threshold = GARDEN_THRESHOLDS[-1]
        metrics["garden_full"] = 1 if any(int(t) >= full_threshold for t in monthly_totals) else 0

    return metrics


def _rule_value(badge: BadgeDefinition, metrics: dict) -> int:
    if badge.rule_type == "category_stars":
        return metrics.get("category_stars", {}).get(badge.category or "", 0)
    return int(metrics.get(badge.rule_type, 0))


def evaluate_badges(db: Session, enrollment_id: int) -> list[StudentBadge]:
    """Check unearned active badges for an enrollment and award any satisfied ones."""
    enrollment = db.get(StudentEnrollment, enrollment_id)
    if enrollment is None:
        return []

    earned_ids = select(StudentBadge.badge_id).where(StudentBadge.enrollment_id == enrollment_id)
    pending_badges = db.scalars(
        select(BadgeDefinition)
        .where(BadgeDefinition.is_active.is_(True), BadgeDefinition.id.not_in(earned_ids))
        .order_by(BadgeDefinition.sort_order, BadgeDefinition.id)
    ).all()
    if not pending_badges:
        return []

    needed_rules = {b.rule_type for b in pending_badges}
    metrics = _enrollment_metrics(db, enrollment_id, needed_rules)
    student = db.get(Student, enrollment.student_id)
    newly_earned: list[StudentBadge] = []

    for badge in pending_badges:
        if _rule_value(badge, metrics) < badge.threshold:
            continue
        try:
            with db.begin_nested():
                sb = StudentBadge(
                    enrollment_id=enrollment_id,
                    academic_year_id=enrollment.academic_year_id,
                    badge_id=badge.id,
                    earned_on=date.today(),
                )
                db.add(sb)
                db.flush()
                if student is not None:
                    db.add(
                        Notification(
                            parent_id=student.parent_id,
                            source_type="badge",
                            source_id=sb.id,
                        )
                    )
                    db.flush()
                newly_earned.append(sb)
        except IntegrityError:
            # Concurrent evaluation already awarded this badge; savepoint rolled back cleanly.
            continue

    return newly_earned


def award_stars(
    db: Session,
    user: User,
    section_id: int,
    awards: list[StarAwardItem],
) -> list[StarEvent]:
    """Award teacher stars to one or more active students in a section."""
    require_section_access(db, user, section_id)
    today = date.today()

    roster = {
        e.id: e
        for e in db.scalars(
            select(StudentEnrollment)
            .join(Student, Student.id == StudentEnrollment.student_id)
            .where(
                StudentEnrollment.section_id == section_id,
                StudentEnrollment.status == "active",
                Student.is_active.is_(True),
            )
        ).all()
    }

    existing_today: dict[int, int] = {}
    target_ids = {item.enrollment_id for item in awards}
    if target_ids:
        rows = db.execute(
            select(StarEvent.enrollment_id, func.coalesce(func.sum(StarEvent.points), 0))
            .where(
                StarEvent.enrollment_id.in_(target_ids),
                StarEvent.awarded_on == today,
                StarEvent.source == "teacher",
                StarEvent.voided_at.is_(None),
            )
            .group_by(StarEvent.enrollment_id)
        ).all()
        existing_today = {eid: int(total) for eid, total in rows}

    running_totals = dict(existing_today)
    created: list[StarEvent] = []

    for item in awards:
        if item.category not in TEACHER_CATEGORY_CODES:
            raise HTTPException(422, f"Invalid star category: {item.category}")
        enrollment = roster.get(item.enrollment_id)
        if enrollment is None:
            raise HTTPException(422, "Student is not in this section's active roster")
        new_total = running_totals.get(enrollment.id, 0) + item.points
        if new_total > DAILY_TEACHER_STAR_CAP:
            raise HTTPException(
                422,
                f"Daily star cap of {DAILY_TEACHER_STAR_CAP} points reached for today",
            )
        running_totals[enrollment.id] = new_total

        note = item.note.strip() if item.note and item.note.strip() else None
        event = StarEvent(
            enrollment_id=enrollment.id,
            academic_year_id=enrollment.academic_year_id,
            section_id=section_id,
            category=item.category,
            points=item.points,
            note=note,
            awarded_on=today,
            source="teacher",
            awarded_by_user_id=user.id,
        )
        db.add(event)
        created.append(event)

    db.flush()
    for eid in target_ids:
        evaluate_badges(db, eid)
    db.commit()
    for event in created:
        db.refresh(event)
    return created


def void_star(db: Session, user: User, star_id: int, reason: str) -> StarEvent:
    """Soft-delete (void) a star event with an audit reason."""
    star = db.get(StarEvent, star_id)
    if star is None:
        raise HTTPException(404, "Star event not found")
    if user.role != "admin" and star.awarded_by_user_id != user.id:
        raise HTTPException(403, "Only the awarding teacher or an admin can void this star")
    if star.voided_at is not None:
        raise HTTPException(422, "This star has already been voided")
    cleaned = reason.strip()
    if not cleaned:
        raise HTTPException(422, "A reason is required to void a star")

    star.voided_at = datetime.now(timezone.utc)
    star.voided_by_user_id = user.id
    star.void_reason = cleaned
    db.commit()
    db.refresh(star)
    return star
