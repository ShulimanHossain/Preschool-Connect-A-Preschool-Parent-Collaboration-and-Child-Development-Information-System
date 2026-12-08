# Manual White-Box & Black-Box Test Cases — Preschool Connect

This document contains structured **white-box** (code-path, boundary, and constraint verification) and **black-box** (end-to-end functional/UI behavior) manual test cases for **Preschool Connect**.

---

## Part 1: White-Box Test Cases

White-box tests verify internal logic, branch conditions, database constraints, and security guards in `backend/app/`.

| ID | Module / File | Internal Path / Condition | Steps / Inputs | Expected Result |
| :--- | :--- | :--- | :--- | :--- |
| **WB-01** | `backend/app/security.py` (`hash_password`, `verify_password`, `needs_password_rehash`) | PBKDF2-SHA256 (`600,000` rounds) vs legacy `$2b$` bcrypt branch | Hash a password with `hash_password("Test@123")`; verify with `verify_password`; pass a `$2b$...` string to `needs_password_rehash` | `pbkdf2_sha256$600000$...` format returned; valid password returns `True`, wrong returns `False`; `$2b$` returns `True` for `needs_password_rehash` |
| **WB-02** | `backend/app/security.py` (`decode_token`) | Signature & expiry validation | Generate a token with `create_token(1)`, modify last 4 characters, pass to `decode_token` | Raises `HTTPException(401, "Invalid or expired access token")` |
| **WB-03** | `backend/app/dependencies.py` (`_load_user`) | `must_change_password` gate (`permit_password_change=False` vs `True`) | Log in as a newly created user with `must_change_password=True`; call `GET /api/v1/auth/me` with that token, then call `PUT /api/v1/auth/password` | `/auth/me` returns HTTP `403` (`"Change your temporary password before accessing the system"`); `/auth/password` succeeds (`200`) and clears `must_change_password` |
| **WB-04** | `backend/app/api/staff.py` (`update_account`) | Teacher deactivation guard (`TeacherAssignment.ended_at IS NULL`) | Attempt `PATCH /api/v1/accounts/{user_id}` with `{"is_active": false}` for a teacher currently assigned to a section | Returns HTTP `409` (`"Reassign the teacher's section before deactivating this account"`) |
| **WB-05** | `backend/app/api/academics.py` (`update_section`) | Capacity lower-bound check against active enrollments | For a section with `N` active students, send `PUT /api/v1/sections/{id}` with `capacity = N - 1` | Returns HTTP `409` (`"Capacity cannot be lower than current active enrollment"`) |
| **WB-06** | `backend/app/service/rewards.py` (`award_stars`) | `DAILY_TEACHER_STAR_CAP = 5` & `TEACHER_CATEGORY_CODES` | Award `3` stars + `3` stars (`6` total) to the same student on the same day; also try awarding category `"home_mission"` as a teacher | Exceeding 5 daily stars returns HTTP `422`/`409` cap error; `"home_mission"` category is rejected because `teacher_awardable=False` |
| **WB-07** | `backend/app/service/rewards.py` (`compute_garden_stage`, `compute_streaks`) | Threshold boundaries `[0, 3, 8, 15, 25]` and streak break rules | Evaluate `compute_garden_stage` at `2, 3, 7, 8, 14, 15, 24, 25`; record attendance `[present, late, present, absent, present]` | Stages transition at exact thresholds (`0→Seed`, `3→Sprout`, `8→Small plant`, `15→Blooming`, `25→Full garden`); `attendance_streak = 3` (stops at `absent`), `ontime_streak = 1` (stops at `late`) |
| **WB-08** | `backend/app/api/attendance.py` (`submit_attendance`) | Full-roster validation (`set(submitted) != roster_ids`) | Submit `POST /api/v1/attendance/sections/{id}` missing one active student or with duplicate `enrollment_id` | Returns HTTP `422` (`"Each student can appear only once"` or `"Submit exactly one status for every active student in the section"`) |
| **WB-09** | `backend/app/api/missions.py` (`submit_mission`) | Duplicate submission & `requires_review=False` auto-approval | Parent submits mission twice; submit a mission with `requires_review=False` | Second submission returns HTTP `409`; `requires_review=False` immediately sets status to `"approved"` and creates `StarEvent` |

---

## Part 2: Black-Box Test Cases

Black-box tests verify end-to-end user workflows through the browser UI and public HTTP contracts without inspecting internal code.

| ID | Feature Area | Preconditions | Test Steps | Expected Result | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **BB-01** | **Portal Navigation & Quick Demo Login** | Server running at `http://127.0.0.1:8000` | 1. Open `/` → click **Portal Login**.<br>2. Click **Parent Portal** → click **Demo Parent Login →**.<br>3. Log out and repeat for **Teacher** and **Admin**. | Each portal redirects directly to `/parent/`, `/teacher/`, or `/admin/` with the user's dashboard loaded and no console errors. | ☐ |
| **BB-02** | **First-Login Temporary Password Flow** | Admin logged in | 1. Admin creates a new Teacher account in **User accounts** and copies the 4-digit key.<br>2. Sign out and sign in at `/signin?portal=teacher` with the new email + 4-digit key.<br>3. Set a new password. | User is prompted to **Set your password** before accessing the Teacher Portal; after updating, user enters the Teacher Portal. | ☐ |
| **BB-03** | **Public Student Registration** | At least 1 active/upcoming academic year, class, and section with open seats | 1. Open `/register`.<br>2. Fill in new parent + student details, select academic year & class, submit. | Registration succeeds; displays generated Parent User ID (`PAR_XX`), Student ID (`STU_XX`), temporary 4-digit password, and auto-assigned section. | ☐ |
| **BB-04** | **Admin Section Transfer & History** | Student enrolled in Section A; Section B has open capacity | 1. Admin opens **Enrollments** → moves student from Section A to Section B with a reason.<br>2. View enrollment history. | Student moves to Section B; history logs `from_section = A`, `to_section = B`, timestamp, and reason. | ☐ |
| **BB-05** | **Teacher Attendance & Parent View** | Teacher assigned to a section with active students | 1. Teacher opens **Attendance**, selects today's date, marks students `present`/`late`/`absent`, and submits.<br>2. Log in as Parent of one student → open **Attendance**. | Teacher sees saved confirmation; Parent sees today's status and remarks; Admin can inspect audit trail (`created`/`updated`). | ☐ |
| **BB-06** | **Stars, Badges & Growth Garden** | Active student in teacher's section | 1. Teacher opens **Rewards** → awards `3` stars for `Kindness` to a student.<br>2. Parent logs in → opens **Rewards & Badges** and **Growth Garden**. | Student's star total increases by `3`; **First Star** (`⭐`) badge unlocks if previously `0`; Growth Garden advances to **Sprout** (`>= 3` stars). | ☐ |
| **BB-07** | **Home-Learning Mission Lifecycle** | Teacher assigned to section; Parent has child in section | 1. Teacher creates a mission (`star_reward = 2`, `requires_review = true`).<br>2. Parent opens **Missions** → marks done with a note.<br>3. Teacher reviews submission → clicks **Approve**. | Parent receives notification for new mission; after Teacher approves, status becomes `approved` and `2` `home_mission` stars are awarded. | ☐ |
| **BB-08** | **Daily Activity Report & Curriculum** | Admin & Teacher accounts | 1. Admin uploads a PDF in **Curriculum**.<br>2. Teacher submits a **Daily Activity Report**.<br>3. Parent views **Activity Reports** and downloads the curriculum PDF. | Parent sees homework/focus/participation report and downloads the exact uploaded PDF. | ☐ |
| **BB-09** | **Role Isolation (Security)** | Parent logged in | 1. While logged in as Parent, manually navigate to `/admin/` or call `GET /api/v1/accounts`. | UI/API blocks access (`403 Forbidden` on API; portal guard redirects or blocks unauthorized views). | ☐ |
