# Preschool Connect

Preschool Connect is a web application for managing preschool accounts, students, classes, sections, enrollments, teacher assignments, and attendance. It includes role-specific portals for administrators, teachers, and parents, backed by a FastAPI API and PostgreSQL database.

## Features

- **Administrators:** manage parent and teacher accounts, student records, academic years, classes, sections, enrollments, and teacher assignments; review attendance and audit history.
- **Teachers:** view assigned sections and student rosters, record attendance, and review attendance history.
- **Parents:** view their children, enrollment details, and attendance records.
- **All users:** sign in with email and password, update their profile, and change temporary passwords on first login.

## Rewards, Growth Garden & Home-Learning Missions

- **Stars & Badges:** Teachers award positive-only stars (1–3 points, capped at 5 teacher points/child/day) across categories like Kindness, Sharing, Listening, and Effort. Stars are never hard-deleted (only voided with a reason). Badges unlock automatically on star milestones, category totals, attendance streaks, full gardens, and approved missions.
- **Growth Garden:** Each child's monthly stars automatically grow an inline SVG garden (`flower`, `tree`, or `rocket` theme) through 5 stages (Seed → Sprout → Small plant → Blooming → Full garden), with a past-month collection.
- **Home-Learning Missions:** Teachers assign weekly mini-missions; parents mark them done with an optional note; teachers approve to award stars.

### Running the app & tests

```bash
# 1. Apply schema on a fresh PostgreSQL database:
#    psql -U postgres -d preschool_db -f backend/database/database.sql
#    (or for existing DBs: psql -U postgres -d preschool_db -f backend/database/migrations/003_rewards_garden_missions.sql)

# 2. Load demo data (optional):
python -m backend.database.seed_rewards_demo

# 3. Run the FastAPI server:
uvicorn backend.app.main:app --reload

# 4. Run the pytest suite:
pytest
```



