"""Phase 0 smoke tests: app health, schema tables, and badge seed."""
from sqlalchemy import text

from backend.app.model import BadgeDefinition


def test_health_and_badge_seed(client, db, seed_data):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["database"] == "connected"

    # Verify all new tables exist and 15 badges are seeded
    badges = db.query(BadgeDefinition).all()
    assert len(badges) == 15

    tables = db.execute(
        text(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
        )
    ).scalars().all()
    for expected in (
        "home_missions",
        "mission_submissions",
        "star_events",
        "badge_definitions",
        "student_badges",
        "student_garden",
    ):
        assert expected in tables
