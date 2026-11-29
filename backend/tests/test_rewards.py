"""Phase 1 tests: Stars & Badges."""
from datetime import date, timedelta

from backend.app.api import attendance as attendance_api
from backend.app.model import BadgeDefinition, Notification, StarEvent, StudentBadge
from backend.app.service.rewards import evaluate_badges
from backend.tests.conftest import auth_headers


def test_award_star_permissions_and_roster(client, seed_data):
    s1 = seed_data["section1"]
    e1 = seed_data["enrollment1"]
    e3 = seed_data["enrollment3"]  # in section2

    # Assigned teacher can award
    r = client.post(
        "/api/v1/rewards/stars",
        headers=auth_headers(seed_data["teacher_user"]),
        json={"section_id": s1.id, "awards": [{"enrollment_id": e1.id, "category": "kindness", "points": 1}]},
    )
    assert r.status_code == 201
    assert len(r.json()) == 1

    # Unassigned teacher gets 403
    r = client.post(
        "/api/v1/rewards/stars",
        headers=auth_headers(seed_data["other_teacher_user"]),
        json={"section_id": s1.id, "awards": [{"enrollment_id": e1.id, "category": "kindness", "points": 1}]},
    )
    assert r.status_code == 403

    # Parent cannot award
    r = client.post(
        "/api/v1/rewards/stars",
        headers=auth_headers(seed_data["parent1_user"]),
        json={"section_id": s1.id, "awards": [{"enrollment_id": e1.id, "category": "kindness", "points": 1}]},
    )
    assert r.status_code == 403

    # Child not in section1's active roster is rejected
    r = client.post(
        "/api/v1/rewards/stars",
        headers=auth_headers(seed_data["teacher_user"]),
        json={"section_id": s1.id, "awards": [{"enrollment_id": e3.id, "category": "kindness", "points": 1}]},
    )
    assert r.status_code == 422


def test_daily_cap_and_mission_exclusion(client, db, seed_data):
    s1 = seed_data["section1"]
    e1 = seed_data["enrollment1"]
    headers = auth_headers(seed_data["teacher_user"])

    # Award 3 + 2 = 5 points today
    r1 = client.post(
        "/api/v1/rewards/stars",
        headers=headers,
        json={"section_id": s1.id, "awards": [{"enrollment_id": e1.id, "category": "kindness", "points": 3}]},
    )
    assert r1.status_code == 201

    # Add a mission-source star today (should NOT count toward teacher daily cap)
    db.add(
        StarEvent(
            enrollment_id=e1.id,
            academic_year_id=seed_data["year"].id,
            section_id=s1.id,
            category="home_mission",
            points=2,
            awarded_on=date.today(),
            source="mission",
            awarded_by_user_id=seed_data["teacher_user"].id,
        )
    )
    db.commit()

    r2 = client.post(
        "/api/v1/rewards/stars",
        headers=headers,
        json={"section_id": s1.id, "awards": [{"enrollment_id": e1.id, "category": "sharing", "points": 2}]},
    )
    assert r2.status_code == 201

    # 6th teacher point today is rejected with 422
    r3 = client.post(
        "/api/v1/rewards/stars",
        headers=headers,
        json={"section_id": s1.id, "awards": [{"enrollment_id": e1.id, "category": "effort", "points": 1}]},
    )
    assert r3.status_code == 422


def test_void_star_audit_and_totals(client, seed_data):
    s1 = seed_data["section1"]
    e1 = seed_data["enrollment1"]
    st1 = seed_data["student1"]
    t_headers = auth_headers(seed_data["teacher_user"])
    p_headers = auth_headers(seed_data["parent1_user"])

    created = client.post(
        "/api/v1/rewards/stars",
        headers=t_headers,
        json={"section_id": s1.id, "awards": [{"enrollment_id": e1.id, "category": "kindness", "points": 2}]},
    ).json()
    star_id = created[0]["id"]

    # Parent cannot void
    r = client.request("DELETE", f"/api/v1/rewards/stars/{star_id}", headers=p_headers, json={"reason": "test"})
    assert r.status_code == 403

    # Empty reason rejected
    r = client.request("DELETE", f"/api/v1/rewards/stars/{star_id}", headers=t_headers, json={"reason": "   "})
    assert r.status_code == 422

    # Teacher voids star
    r = client.request("DELETE", f"/api/v1/rewards/stars/{star_id}", headers=t_headers, json={"reason": "Wrong child"})
    assert r.status_code == 200
    assert r.json()["void_reason"] == "Wrong child"

    # Voiding twice is rejected
    r = client.request("DELETE", f"/api/v1/rewards/stars/{star_id}", headers=t_headers, json={"reason": "Again"})
    assert r.status_code == 422

    # Excluded from summary total
    summary = client.get(f"/api/v1/rewards/students/{st1.id}/summary", headers=p_headers).json()
    assert summary["total_this_year"] == 0


def test_first_star_badge_and_notification(client, db, seed_data):
    s1 = seed_data["section1"]
    e1 = seed_data["enrollment1"]
    t_headers = auth_headers(seed_data["teacher_user"])
    p_headers = auth_headers(seed_data["parent1_user"])

    # First star unlocks first_star once
    client.post(
        "/api/v1/rewards/stars",
        headers=t_headers,
        json={"section_id": s1.id, "awards": [{"enrollment_id": e1.id, "category": "kindness", "points": 1}]},
    )
    # Second star does not duplicate it
    client.post(
        "/api/v1/rewards/stars",
        headers=t_headers,
        json={"section_id": s1.id, "awards": [{"enrollment_id": e1.id, "category": "sharing", "points": 1}]},
    )
    # Concurrent/manual re-evaluation does not duplicate or error
    evaluate_badges(db, e1.id)
    db.commit()

    badges = db.query(StudentBadge).filter(StudentBadge.enrollment_id == e1.id).all()
    assert len(badges) == 1

    notifs = client.get("/api/v1/notifications", headers=p_headers).json()
    badge_notifs = [n for n in notifs if n["source_type"] == "badge"]
    assert len(badge_notifs) == 1
    assert "First Star" in badge_notifs[0]["title"]


def test_category_badge_counts_only_its_category(client, db, seed_data):
    e1 = seed_data["enrollment1"]
    s1 = seed_data["section1"]
    # 9 kindness + 5 sharing -> kind_heart (threshold 10) should NOT unlock yet
    for _ in range(3):
        db.add(StarEvent(
            enrollment_id=e1.id, academic_year_id=seed_data["year"].id, section_id=s1.id,
            category="kindness", points=3, awarded_on=date.today(), source="teacher",
            awarded_by_user_id=seed_data["teacher_user"].id,
        ))
    db.add(StarEvent(
        enrollment_id=e1.id, academic_year_id=seed_data["year"].id, section_id=s1.id,
        category="sharing", points=3, awarded_on=date.today(), source="teacher",
        awarded_by_user_id=seed_data["teacher_user"].id,
    ))
    db.commit()
    evaluate_badges(db, e1.id)
    db.commit()

    codes = {
        b.code for b in db.query(BadgeDefinition)
        .join(StudentBadge, StudentBadge.badge_id == BadgeDefinition.id)
        .filter(StudentBadge.enrollment_id == e1.id)
        .all()
    }
    assert "kind_heart" not in codes

    # +1 kindness -> 10 kindness -> kind_heart unlocks
    db.add(StarEvent(
        enrollment_id=e1.id, academic_year_id=seed_data["year"].id, section_id=s1.id,
        category="kindness", points=1, awarded_on=date.today(), source="teacher",
        awarded_by_user_id=seed_data["teacher_user"].id,
    ))
    db.commit()
    evaluate_badges(db, e1.id)
    db.commit()

    codes = {
        b.code for b in db.query(BadgeDefinition)
        .join(StudentBadge, StudentBadge.badge_id == BadgeDefinition.id)
        .filter(StudentBadge.enrollment_id == e1.id)
        .all()
    }
    assert "kind_heart" in codes


def test_attendance_streaks_and_non_blocking_hook(client, db, seed_data, monkeypatch):
    s1 = seed_data["section1"]
    e1 = seed_data["enrollment1"]
    e2 = seed_data["enrollment2"]
    t_headers = auth_headers(seed_data["teacher_user"])

    start = date(2026, 2, 1)
    # Day 0: absent, Days 1..4: present, Day 5: late -> attendance streak = 5, on-time streak = 0
    statuses = ["absent", "present", "present", "present", "present", "late"]
    for idx, st in enumerate(statuses):
        r = client.post(
            f"/api/v1/attendance/sections/{s1.id}",
            headers=t_headers,
            json={
                "attendance_date": (start + timedelta(days=idx)).isoformat(),
                "records": [
                    {"enrollment_id": e1.id, "status": st},
                    {"enrollment_id": e2.id, "status": "present"},
                ],
            },
        )
        assert r.status_code == 200

    summary = client.get(
        f"/api/v1/rewards/students/{seed_data['student1'].id}/summary",
        headers=auth_headers(seed_data["parent1_user"]),
    ).json()
    assert summary["attendance_streak"] == 5
    assert summary["ontime_streak"] == 0
    assert any(b["code"] == "streak_5" for b in summary["badges"])

    # Now make evaluate_badges throw and verify attendance submission still succeeds
    def boom(*args, **kwargs):
        raise RuntimeError("Simulated badge engine failure")

    monkeypatch.setattr(attendance_api, "evaluate_badges", boom)
    r = client.post(
        f"/api/v1/attendance/sections/{s1.id}",
        headers=t_headers,
        json={
            "attendance_date": (start + timedelta(days=10)).isoformat(),
            "records": [
                {"enrollment_id": e1.id, "status": "present"},
                {"enrollment_id": e2.id, "status": "present"},
            ],
        },
    )
    assert r.status_code == 200
