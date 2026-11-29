"""Phase 2 tests: Growth Garden stages, month boundaries, themes, and garden_bloom badge."""
from datetime import date

from backend.app.model import BadgeDefinition, StarEvent, StudentBadge
from backend.app.service.rewards import compute_garden_stage, evaluate_badges
from backend.tests.conftest import auth_headers


def test_garden_stage_thresholds():
    assert compute_garden_stage(0)[0] == 0
    assert compute_garden_stage(2)[0] == 0
    assert compute_garden_stage(3)[0] == 1
    assert compute_garden_stage(8)[0] == 2
    assert compute_garden_stage(15)[0] == 3
    assert compute_garden_stage(25)[0] == 4


def test_garden_month_boundaries_and_history(client, db, seed_data):
    e1 = seed_data["enrollment1"]
    s1 = seed_data["section1"]
    st1 = seed_data["student1"]
    p_headers = auth_headers(seed_data["parent1_user"])

    # 25 stars on Jan 31, 2026 -> Full garden in 2026-01, 0 in 2026-02
    for _ in range(8):
        db.add(StarEvent(
            enrollment_id=e1.id, academic_year_id=seed_data["year"].id, section_id=s1.id,
            category="kindness", points=3, awarded_on=date(2026, 1, 31), source="teacher",
            awarded_by_user_id=seed_data["teacher_user"].id,
        ))
    db.add(StarEvent(
        enrollment_id=e1.id, academic_year_id=seed_data["year"].id, section_id=s1.id,
        category="effort", points=1, awarded_on=date(2026, 1, 31), source="teacher",
        awarded_by_user_id=seed_data["teacher_user"].id,
    ))
    db.commit()
    evaluate_badges(db, e1.id)
    db.commit()

    jan = client.get(f"/api/v1/garden/students/{st1.id}?month=2026-01", headers=p_headers).json()
    assert jan["stars"] == 25
    assert jan["stage"] == 4
    assert jan["stage_name"] == "Full garden"

    feb = client.get(f"/api/v1/garden/students/{st1.id}?month=2026-02", headers=p_headers).json()
    assert feb["stars"] == 0
    assert feb["stage"] == 0

    hist = client.get(f"/api/v1/garden/students/{st1.id}/history", headers=p_headers).json()
    assert len(hist) == 1
    assert hist[0]["month"] == "2026-01"
    assert hist[0]["stage"] == 4

    # garden_bloom badge unlocked
    codes = {
        b.code for b in db.query(BadgeDefinition)
        .join(StudentBadge, StudentBadge.badge_id == BadgeDefinition.id)
        .filter(StudentBadge.enrollment_id == e1.id)
        .all()
    }
    assert "garden_bloom" in codes


def test_garden_theme_ownership(client, seed_data):
    st1 = seed_data["student1"]
    p1_headers = auth_headers(seed_data["parent1_user"])
    p2_headers = auth_headers(seed_data["parent2_user"])

    # Own parent can set theme
    r = client.put(f"/api/v1/garden/students/{st1.id}/theme", headers=p1_headers, json={"theme": "rocket"})
    assert r.status_code == 200
    assert r.json()["theme"] == "rocket"

    # Other parent gets 403 on both read and write
    assert client.get(f"/api/v1/garden/students/{st1.id}", headers=p2_headers).status_code == 403
    assert client.put(
        f"/api/v1/garden/students/{st1.id}/theme", headers=p2_headers, json={"theme": "tree"}
    ).status_code == 403
