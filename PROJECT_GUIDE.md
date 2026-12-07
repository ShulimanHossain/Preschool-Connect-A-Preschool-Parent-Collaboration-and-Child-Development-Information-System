# Preschool Connect — Full Project Guide, Architecture & Local Setup

**Preschool Connect** is a full-stack web application for preschool management, parent-teacher collaboration, and child development tracking. It provides role-based portals for **Administrators**, **Teachers**, and **Parents**, along with public enrollment pages, backed by a **FastAPI** REST API, **SQLAlchemy 2.0**, and **PostgreSQL**.

---

## 1. Tech Stack

- **Backend:** Python, FastAPI (`>=0.115,<1.0`), Uvicorn (`>=0.30,<1.0`), SQLAlchemy (`>=2.0,<3.0`), `psycopg[binary]` (`>=3.2,<4.0`), `python-dotenv`, `bcrypt`
- **Database:** PostgreSQL (schema defined in [`backend/database/database.sql`](backend/database/database.sql))
- **Authentication:** Custom HS256 JWT bearer tokens + PBKDF2-SHA256 (`600,000` rounds) / bcrypt password verification
- **Frontend:** Vanilla HTML5, CSS3, and ES6+ JavaScript modules served directly by FastAPI `StaticFiles`

---

## 2. Full Directory & File Structure

```text
.
├── README.md                          # Brief project overview
├── PROJECT_GUIDE.md                   # This comprehensive guide
├── .gitignore                         # Git ignore rules
├── backend/
│   ├── requirements.txt               # Python dependencies
│   ├── database/
│   │   ├── __init__.py
│   │   ├── database.py                # Loads .env and creates the SQLAlchemy PostgreSQL engine
│   │   └── database.sql               # Full PostgreSQL DDL (17 tables, indexes, constraints, badge seeds)
│   └── app/
│       ├── __init__.py
│       ├── main.py                    # FastAPI app, router registration (/api/v1), HTML routes, /health, StaticFiles mount
│       ├── settings.py                # Reads JWT_SECRET and ACCESS_TOKEN_MINUTES from environment
│       ├── db.py                      # SQLAlchemy SessionLocal and get_db() dependency
│       ├── dependencies.py            # Bearer auth, current_user, password_change_user, role guards (AdminUser, TeacherUser, ParentUser)
│       ├── security.py                # PBKDF2-SHA256/bcrypt hashing & HS256 JWT creation/verification
│       ├── api/
│       │   ├── __init__.py
│       │   ├── auth.py                # /api/v1/auth/* (login, me, password update)
│       │   ├── profiles.py            # /api/v1/profiles/me (update own name/phone)
│       │   ├── staff.py               # /api/v1/accounts/* (create/search/update/reset-password for parents, teachers, admins)
│       │   ├── students.py            # /api/v1/students/* (CRUD, search, by-class, details, archive)
│       │   ├── academics.py           # Academic years, classes, sections, enrollments, transfers, teacher assignments, public registration
│       │   ├── attendance.py          # /api/v1/attendance/* (rosters, submit, list, audit history, section/student summaries)
│       │   ├── features.py            # Daily activity reports, curriculum upload/download, announcements, meetings, notifications
│       │   ├── missions.py            # Home-learning missions, parent submissions, teacher review
│       │   └── rewards.py             # Star awards, voiding, badge catalogue/progress, monthly growth garden & themes
│       ├── model/
│       │   ├── __init__.py
│       │   └── entities.py            # SQLAlchemy ORM models mapping all 17 PostgreSQL tables
│       ├── schemas/
│       │   ├── __init__.py
│       │   ├── api.py                 # Pydantic request/response schemas for auth, accounts, students, academics, attendance
│       │   └── rewards.py             # Pydantic schemas for stars, badges, and garden theme updates
│       └── service/
│           ├── __init__.py
│           ├── access.py              # Role-based access helpers (require_section_access, require_child_access)
│           ├── accounts.py            # User code generation (ADM-01, TCH_01, PAR_01, STU_01), 4-digit temp passwords, account creation
│           ├── rewards.py             # Star awarding/voiding rules, attendance/on-time streaks, garden stage & badge evaluation
│           └── rewards_config.py      # Central constants (8 star categories, daily cap=5, garden thresholds & themes)
└── frontend/
    ├── index.html                     # Redirects to HomePage/index.html
    ├── HomePage/
    │   ├── index.html                 # Public preschool landing page ("Little Stars Preschool")
    │   ├── styles.css & script.js     # Landing page styling and interactive animations
    │   ├── home.css & home.js         # Additional home page assets
    │   ├── portal.html & portal.css   # Role/portal selection page
    │   ├── signin.html & login.js     # Sign-in page & forced first-login password change flow
    │   └── register.html & register.js# Public self-service student registration & automatic section placement
    ├── admin/
    │   ├── index.html                 # Admin Portal shell
    │   ├── admin.css                  # Admin Portal styles
    │   └── admin.js                   # Admin views: Overview, Accounts, Students, Teachers, Academics, Section Details, Enrollments, Attendance, Rewards, Curriculum, Announcements, Meetings, Profile
    ├── teacher/
    │   ├── index.html                 # Teacher Portal shell
    │   ├── teacher.css                # Teacher Portal styles
    │   └── teacher.js                 # Teacher views: Overview, My Section, Attendance, Rewards, Missions, Activity Reports, Curriculum, Announcements, Profile
    ├── parent/
    │   ├── index.html                 # Parent Portal shell
    │   ├── parent.css                 # Parent Portal styles
    │   └── parent.js                  # Parent views: Dashboard, My Children, Rewards & Badges, Growth Garden, Missions, Attendance, Activity Reports, Curriculum, Notifications, Profile
    └── shared/
        ├── api.js                     # Fetch wrapper, auth token storage, HTML escaping, date helpers
        ├── base.css                   # Base typography, layout, buttons, forms, tables
        ├── bg.js                      # Background visual effects
        ├── login.css                  # Auth & registration page styles
        ├── portal.css & portal.js     # Shared portal layout, sidebar navigation, toast notifications, profile view
        ├── attendance.js              # Shared attendance taking & history UI (Admin & Teacher)
        ├── features.js                # Shared Activity Reports, Curriculum, Announcements, Meetings UI
        ├── missions.js                # Shared Home-Learning Missions UI (Teacher & Parent)
        ├── rewards.css & rewards.js   # Shared Stars & Badges UI (Admin, Teacher, Parent)
        └── garden.js                  # Interactive SVG Growth Garden & monthly history UI (Parent)
```

---

## 3. Full Feature List (Detailed)

### A. Authentication, Security & Profiles
- **Dual-Identifier Login:** Users sign in with either their email address or generated `user_code` (`ADM-01`, `TCH_01`, `PAR_01`).
- **Temporary Password Enforcement:** Newly created accounts receive a 4-digit temporary password (`must_change_password = TRUE`). Users are blocked from all system endpoints (HTTP `403`) until they update their password via `PUT /api/v1/auth/password`.
- **Profile Management:** All authenticated users can update their `full_name` and `phone` via `PUT /api/v1/profiles/me`.
- **Role-Based Access Control (RBAC):** FastAPI dependencies (`AdminUser`, `TeacherUser`, `ParentUser`, `CurrentUser`) enforce strict data isolation so teachers only access their currently assigned section and parents only access their own children.

### B. Public Pages & Self-Service Registration
- **Landing Page (`/`):** Public preschool showcase with program overview, activities, and navigation to registration and portal login.
- **Portal Selector (`/portal.html`) & Sign-In (`/signin`):** Entry points for Admin, Teacher, and Parent portals.
- **Public Student Registration (`/register`):**
  - Lists active/upcoming academic years and active classes (`GET /api/v1/public/enrollment-options`).
  - Supports looking up existing parents by User ID or email (`GET /api/v1/public/parents/lookup`) or existing students by Student ID (`GET /api/v1/public/students/lookup`).
  - Automatically assigns the student to the first section in the selected class that has available capacity, creating parent/student user accounts as needed (`POST /api/v1/public/enrollments/register`).

### C. Administrator Portal (`/admin/`)
1. **Overview:** Live summary counts of user accounts, students, academic years, and enrollments.
2. **User Accounts:**
   - Create Teacher or Admin accounts (generates `TCH_XX` / `ADM-XX` code + 4-digit one-time key).
   - Search accounts by User ID or email (`GET /api/v1/accounts/search`).
   - Reset user passwords (generates new 4-digit temporary key and sets `must_change_password = TRUE`).
   - Activate or deactivate accounts (prevents deactivating teachers who still have an active section assignment).
3. **Students & Teachers:**
   - Search students by Student ID, name, or parent ID/email; filter active students by class and section.
   - View full student detail modal/panel: profile info, current enrollment, attendance history, and teacher daily remarks.
   - Create, edit, and archive (`is_active = FALSE`) student records.
   - View teacher directory with current section/class assignments.
4. **Academic Structure & Section Details:**
   - Create/edit **Academic Years** (enforces a single `active` year at a time via partial unique index).
   - Create/edit **Classes** per academic year.
   - Create/edit **Sections** with capacity validation (cannot shrink capacity below active enrollment) and assign/reassign teachers (enforces 1 active teacher per section and 1 active section per teacher).
   - Inspect **Section Details**: assigned teacher info and active student roster.
5. **Enrollments & Transfers:**
   - Complete enrollment workflow (`POST /api/v1/enrollments/complete`) supporting new or existing parents and students.
   - Move students between sections within the same academic year (`POST /api/v1/enrollments/{id}/move`) with full audit trail in `enrollment_section_history`.
6. **Attendance & Audit:** Take/edit section attendance, inspect per-record `attendance_audit` logs (`created` / `updated` with old/new status & remarks), and view section summaries or student attendance history.
7. **Rewards Overview:** Read-only per-section metrics (stars awarded this month, badges earned, missions assigned vs. completed) without child-to-child leaderboards.
8. **Curriculum, Announcements & Meetings:**
   - Upload (up to 10 MB, base64-encoded), replace, or delete one curriculum document per class/academic year.
   - Publish announcements targeting the whole `school`, a `class`, or a `section` (automatically notifies relevant parents).
   - Schedule or cancel parent-teacher meetings targeting a `section` or individual `parent`.

### D. Teacher Portal (`/teacher/`)
1. **Overview & My Section:** View assigned section(s) and active student roster with parent contact details.
2. **Attendance:** Mark daily attendance (`present`, `absent`, `late`) and remarks for every active student in the assigned section; automatically triggers badge evaluation for attendance and on-time streaks.
3. **Rewards (Stars):**
   - Award `1–3` stars per event across 7 categories: `kindness`, `sharing`, `listening`, `tidy_up`, `effort`, `teamwork`, `good_behavior`.
   - Enforces a daily teacher cap of **5 stars per student** (`DAILY_TEACHER_STAR_CAP = 5`).
   - View section star overview (today, this month, this year) and void mistakenly awarded stars with a reason.
4. **Home-Learning Missions:**
   - Create, edit, and close missions for the assigned section with `1–3` star rewards, start/due dates, and optional `requires_review` toggle.
   - Review parent submissions (`approved` awards `home_mission` stars and evaluates badges; `redo` sends feedback to the parent).
5. **Daily Activity Reports:** Submit or update daily reports per student covering `homework_status` (`completed`, `partial`, `not_completed`, `not_assigned`), `focus_level` (`excellent`, `good`, `needs_support`), `participation` (`active`, `moderate`, `quiet`), and remarks.
6. **Curriculum & Announcements:** Download class curriculum documents; view school/class/section announcements and post section-level announcements.

### E. Parent Portal (`/parent/`)
1. **Dashboard:** Quick overview of active children, attendance stats, unread notifications, and latest rewards/garden progress.
2. **My Children:** View child profiles, academic year, class, section, and enrollment status.
3. **Rewards & Badges:**
   - View total stars (all-time, this year, this month), category breakdown, and current attendance/on-time streaks.
   - Track earned badges and progress toward locked badges (15 seeded badges across `total_stars`, `category_stars`, `attendance_streak`, `ontime_streak`, `missions_approved`, and `garden_full`).
4. **Growth Garden:**
   - Visual monthly growth tracker with 5 stages based on monthly stars: **Seed** (`0`), **Sprout** (`3`), **Small plant** (`8`), **Blooming** (`15`), **Full garden** (`25`).
   - Choose and save a child's garden theme (`flower`, `tree`, or `rocket`) and browse past months' garden history.
5. **Home-Learning Missions:** View active and closed missions for each child, submit completion with an optional parent note, and read teacher feedback.
6. **Attendance & Activity Reports:** Filter and review daily attendance records and teacher activity reports by child and date range.
7. **Curriculum & Notifications:** Download class curriculum files and manage notifications (announcements, meetings, new/reviewed missions, earned badges) with unread count and mark-read actions.

---

## 4. Database Schema Summary

Defined in [`backend/database/database.sql`](backend/database/database.sql) (17 tables):

| Domain | Tables |
| :--- | :--- |
| **Accounts & Profiles** | `users`, `parents`, `teachers`, `authorities`, `students` |
| **Academics & Staffing** | `academic_years`, `classes`, `sections`, `student_enrollments`, `enrollment_section_history`, `teacher_assignments` |
| **Attendance** | `attendance`, `attendance_audit` |
| **Collaboration** | `daily_activity_reports`, `curriculum_documents`, `announcements`, `meetings`, `notifications` |
| **Gamification & Missions** | `home_missions`, `mission_submissions`, `star_events`, `badge_definitions` (15 seeded rows), `student_badges`, `student_garden` |

---

## 5. API Endpoint Reference

All API routes are mounted under `/api/v1` (plus `/health` at root). Interactive Swagger UI is available at `/docs`.

- **Health:** `GET /health`
- **Auth & Profiles:** `POST /api/v1/auth/login`, `GET /api/v1/auth/me`, `PUT /api/v1/auth/password`, `PUT /api/v1/profiles/me`
- **Accounts (Admin):** `POST /api/v1/accounts/{parents|teachers|admins}`, `GET /api/v1/accounts`, `GET /api/v1/accounts/search`, `GET /api/v1/accounts/parents`, `GET /api/v1/accounts/parents/lookup`, `GET /api/v1/accounts/teachers`, `GET /api/v1/accounts/teachers/details`, `PATCH /api/v1/accounts/{user_id}`, `POST /api/v1/accounts/{user_id}/reset-password`
- **Students:** `GET /api/v1/students`, `GET /api/v1/students/search`, `GET /api/v1/students/by-class`, `GET /api/v1/students/{id}`, `GET /api/v1/students/{id}/details`, `POST /api/v1/students`, `PUT /api/v1/students/{id}`, `POST /api/v1/students/{id}/archive`
- **Academics & Enrollments:** `GET/POST/PUT /api/v1/academic-years`, `GET/POST/PUT /api/v1/classes`, `GET/POST/PUT /api/v1/sections`, `GET /api/v1/sections/{id}/details`, `GET/POST /api/v1/enrollments`, `POST /api/v1/enrollments/complete`, `POST /api/v1/enrollments/{id}/move`, `GET /api/v1/enrollments/{id}/history`, `GET /api/v1/teacher-assignments`, `PUT /api/v1/sections/{id}/teacher`
- **Public Registration:** `GET /api/v1/public/enrollment-options`, `GET /api/v1/public/parents/lookup`, `GET /api/v1/public/students/lookup`, `POST /api/v1/public/enrollments/register`
- **Attendance:** `GET /api/v1/attendance/sections/{id}/roster`, `POST /api/v1/attendance/sections/{id}`, `GET /api/v1/attendance`, `GET /api/v1/attendance/{id}/audit`, `GET /api/v1/attendance/history/section/{id}`, `GET /api/v1/attendance/history/student`
- **Activity Reports, Curriculum, Comms:** `GET /api/v1/activity-reports/sections/{id}/roster`, `POST /api/v1/activity-reports/sections/{id}`, `GET /api/v1/activity-reports`, `GET/POST /api/v1/curriculum`, `GET /api/v1/curriculum/{id}/download`, `DELETE /api/v1/curriculum/{id}`, `GET/POST /api/v1/announcements`, `GET/POST/PUT /api/v1/meetings`, `GET /api/v1/notifications`, `PUT /api/v1/notifications/read-all`, `PUT /api/v1/notifications/{id}/read`
- **Missions:** `GET/POST /api/v1/missions`, `PUT /api/v1/missions/{id}`, `POST /api/v1/missions/{id}/close`, `GET/POST /api/v1/missions/{id}/submissions`, `PUT /api/v1/mission-submissions/{id}/review`
- **Rewards & Garden:** `GET /api/v1/rewards/categories`, `GET/POST /api/v1/rewards/stars`, `DELETE /api/v1/rewards/stars/{id}`, `GET /api/v1/rewards/sections/{id}/overview`, `GET /api/v1/rewards/overview`, `GET /api/v1/badges`, `GET /api/v1/rewards/students/{id}/badges`, `GET /api/v1/rewards/students/{id}/summary`, `GET /api/v1/garden/students/{id}`, `GET /api/v1/garden/students/{id}/history`, `PUT /api/v1/garden/students/{id}/theme`

---

## 6. How to Run Locally

### Prerequisites
- **Python 3.11+**
- **PostgreSQL 14+** (running locally or accessible via connection string)

### Step 1: Create a Virtual Environment & Install Dependencies
From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
```

### Step 2: Set Up the PostgreSQL Database
Create a database (default expected name is `preschool_db`) and execute [`backend/database/database.sql`](backend/database/database.sql):

```powershell
createdb -U postgres preschool_db
psql -U postgres -d preschool_db -f backend\database\database.sql
```

*(Alternatively, run the contents of `backend/database/database.sql` in pgAdmin or DBeaver against your `preschool_db` database.)*

### Step 3: Create `.env` in the Repository Root
[`backend/database/database.py`](backend/database/database.py) and [`backend/app/settings.py`](backend/app/settings.py) read environment variables from `.env` in the project root. Create a `.env` file with:

```env
# Option A: Full connection string
# DATABASE_URL=postgresql://postgres:your_password@localhost:5432/preschool_db

# Option B: Individual connection parameters (used if DATABASE_URL is not set)
DB_HOST=localhost
DB_PORT=5432
DB_NAME=preschool_db
DB_USER=postgres
DB_PASSWORD=your_password

# JWT Configuration (required)
JWT_SECRET=replace-with-a-long-random-secret-key
ACCESS_TOKEN_MINUTES=30
```

### Step 4: Bootstrap an Initial Admin Account
[`backend/database/database.sql`](backend/database/database.sql) seeds the 15 `badge_definitions` rows, but does not include a default admin user. Run this one-time Python command from the repository root to create `ADM-01` (change email/password as desired):

```powershell
python -c "from backend.app.db import SessionLocal; from backend.app.model import User, Authority; from backend.app.security import hash_password; db=SessionLocal(); u=User(user_code='ADM-01', email='admin@preschool.local', password_hash=hash_password('admin123'), role='admin', must_change_password=False); db.add(u); db.flush(); db.add(Authority(user_id=u.id, full_name='System Admin', phone='0000000000', designation='Principal')); db.commit(); print('Created ADM-01 / admin@preschool.local')"
```

### Step 5: Start the Application Server
Run Uvicorn from the **repository root** so `backend.app.main` resolves cleanly:

```powershell
uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

### Step 6: Open in Browser
- **Landing Page:** http://127.0.0.1:8000/
- **Portal Selector:** http://127.0.0.1:8000/portal.html
- **Sign In:** http://127.0.0.1:8000/signin
- **Public Student Registration:** http://127.0.0.1:8000/register
- **API Docs (Swagger):** http://127.0.0.1:8000/docs
- **Health Check:** http://127.0.0.1:8000/health
