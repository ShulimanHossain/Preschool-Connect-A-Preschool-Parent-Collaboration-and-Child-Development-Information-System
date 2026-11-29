"""Phase 3 tests: Home-Learning Missions and Privacy/Access checks."""
from datetime import date, timedelta

from backend.app.model import BadgeDefinition, StarEvent, StudentBadge
from backend.tests.conftest import auth_headers


def test_mission_lifecycle_and_notifications(client, db, seed_data):
    s1 = seed_data["section1"]
    st1 = seed_data["student1"]
    st3 = seed_data["student3"]  # in section2, parent2
    t_headers = auth_headers(seed_data["teacher_user"])
    p1_headers = auth_headers(seed_data["parent1_user"])
    p2_headers = auth_headers(seed_data["parent2_user"])

    # Unassigned teacher cannot create mission in section1
    r = client.post(
        "/api/v1/missions",
        headers=auth_headers(seed_data["other_teacher_user"]),
        json={
            "section_id": s1.id,
            "title": "Count 5 spoons",
            "instructions": "Count 5 spoons at dinner",
            "star_reward": 2,
            "start_date": date.today().isoformat(),
            "due_date": (date.today() + timedelta(days=5)).isoformat(),
        },
    )
    assert r.status_code == 403

    # Assigned teacher creates mission
    r = client.post(
        "/api/v1/missions",
        headers=t_headers,
        json={
            "section_id": s1.id,
            "title": "Find 3 red things",
            "instructions": "Find 3 red objects at home",
            "star_reward": 2,
            "start_date": date.today().isoformat(),
            "due_date": (date.today() + timedelta(days=5)).isoformat(),
            "requires_review": True,
        },
    )
    assert r.status_code == 201
    mission_id = r.json()["id"]

    # Parent1 notified, Parent2 not notified
    p1_notifs = client.get("/api/v1/notifications", headers=p1_headers).json()
    p2_notifs = client.get("/api/v1/notifications", headers=p2_headers).json()
    assert any(n["source_type"] == "mission" and n["source_id"] == mission_id for n in p1_notifs)
    assert not any(n["source_type"] == "mission" for n in p2_notifs)

    # Parent2 cannot submit for Parent1's child
    r = client.post(
        f"/api/v1/missions/{mission_id}/submissions",
        headers=p2_headers,
        json={"student_id": st1.id},
    )
    assert r.status_code == 403

    # Parent2 cannot submit their own child (who is in section2) for section1's mission
    r = client.post(
        f"/api/v1/missions/{mission_id}/submissions",
        headers=p2_headers,
        json={"student_id": st3.id},
    )
    assert r.status_code == 422

    # Parent1 submits twice -> idempotent
    r1 = client.post(
        f"/api/v1/missions/{mission_id}/submissions",
        headers=p1_headers,
        json={"student_id": st1.id, "parent_note": "Found apple, ball, cup"},
    )
    assert r1.status_code == 200
    sub_id = r1.json()["id"]

    r2 = client.post(
        f"/api/v1/missions/{mission_id}/submissions",
        headers=p1_headers,
        json={"student_id": st1.id, "parent_note": "Updated note"},
    )
    assert r2.status_code == 200
    assert r2.json()["id"] == sub_id

    # Teacher requests redo, then approves -> only ONE star event created
    r = client.put(
        f"/api/v1/mission-submissions/{sub_id}/review",
        headers=t_headers,
        json={"decision": "redo", "feedback": "Try finding one more!"},
    )
    assert r.status_code == 200
    assert r.json()["status"] == "redo"

    r = client.put(
        f"/api/v1/mission-submissions/{sub_id}/review",
        headers=t_headers,
        json={"decision": "approved", "feedback": "Awesome!"},
    )
    assert r.status_code == 200
    assert r.json()["status"] == "approved"

    # Repeat approve call -> still only ONE star event
    r = client.put(
        f"/api/v1/mission-submissions/{sub_id}/review",
        headers=t_headers,
        json={"decision": "approved"},
    )
    assert r.status_code == 200

    stars = db.query(StarEvent).filter(StarEvent.mission_submission_id == sub_id).all()
    assert len(stars) == 1
    assert stars[0].points == 2
    assert stars[0].category == "home_mission"

    # mission_starter badge unlocked
    codes = {
        b.code for b in db.query(BadgeDefinition)
        .join(StudentBadge, StudentBadge.badge_id == BadgeDefinition.id)
        .filter(StudentBadge.enrollment_id == seed_data["enrollment1"].id)
        .all()
    }
    assert "mission_starter" in codes


def test_mission_auto_approve_and_close(client, db, seed_data):
    s1 = seed_data["section1"]
    st1 = seed_data["student1"]
    st2 = seed_data["student2"]
    t_headers = auth_headers(seed_data["teacher_user"])
    p1_headers = auth_headers(seed_data["parent1_user"])

    # requires_review = False
    r = client.post(
        "/api/v1/missions",
        headers=t_headers,
        json={
            "section_id": s1.id,
            "title": "Water a plant",
            "instructions": "Help water a plant",
            "star_reward": 1,
            "start_date": date.today().isoformat(),
            "due_date": (date.today() + timedelta(days=3)).isoformat(),
            "requires_review": False,
        },
    )
    mission_id = r.json()["id"]

    sub = client.post(
        f"/api/v1/missions/{mission_id}/submissions",
        headers=p1_headers,
        json={"student_id": st1.id},
    ).json()
    assert sub["status"] == "approved"
    assert db.query(StarEvent).filter(StarEvent.mission_submission_id == sub["id"]).count() == 1

    # Close mission -> new submission rejected
    r_close = client.post(f"/api/v1/missions/{mission_id}/close", headers=t_headers)
    assert r_close.status_code == 200
    assert r_close.json()["status"] == "closed"

    r_late = client.post(
        f"/api/v1/missions/{mission_id}/submissions",
        headers=p1_headers,
        json={"student_id": st2.id},
    )
    assert r_late.status_code == 422


def test_privacy_cross_child_and_cross_section(client, seed_data):
    st1 = seed_data["student1"]
    s1 = seed_data["section1"]
    p2_headers = auth_headers(seed_data["parent2_user"])
    t2_headers = auth_headers(seed_data["other_teacher_user"])

    assert client.get(f"/api/v1/rewards/stars?student_id={st1.id}", headers=p2_headers).status_code == 403
    assert client.get(f"/api/v1/rewards/students/{st1.id}/summary", headers=p2_headers).status_code == 403
    assert client.get(f"/api/v1/rewards/students/{st1.id}/badges", headers=p2_headers).status_code == 403
    assert client.get(f"/api/v1/garden/students/{st1.id}", headers=p2_headers).status_code == 403
    assert client.get(f"/api/v1/missions?student_id={st1.id}", headers=p2_headers).status_code == 403

    assert client.get(f"/api/v1/rewards/sections/{s1.id}/overview", headers=t2_headers).status_code == 403
    assert client.get(f"/api/v1/rewards/stars?section_id={s1.id}", headers=t2_headers).status_code == 403
