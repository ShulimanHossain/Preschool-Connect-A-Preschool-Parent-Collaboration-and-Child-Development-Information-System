# Preschool Connect

**A Preschool–Parent Collaboration & Child Development Information System**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-14%2B-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Status](https://img.shields.io/badge/Status-Tested-2EA44F)](#)

Preschool Connect is a full-stack web application designed to streamline preschool administration, classroom management, and parent-teacher collaboration. It provides dedicated portals for **Administrators**, **Teachers**, and **Parents**, alongside public enrollment pages, backed by a **FastAPI** REST API and **PostgreSQL**.

🌐 **Live Website:** [https://preschool-connect-a-preschool-parent.onrender.com/](https://preschool-connect-a-preschool-parent.onrender.com/)

---

## Table of Contents

- [Key Features](#key-features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Application URLs](#application-urls)
- [Documentation](#documentation)

---

## Key Features

| Role / Area | Capabilities |
| :--- | :--- |
| **Administrator** | Manage parent, teacher, and admin accounts (`user_code` generation & 4-digit temporary passwords); manage student records; configure academic years, classes, and capacity-bounded sections; handle enrollments & section transfers with audit history; assign teachers; review attendance & audit logs; view read-only rewards summaries; upload class curriculum documents; publish announcements; schedule parent-teacher meetings. |
| **Teacher** | View assigned sections and student rosters; record & update daily attendance (`present`, `absent`, `late`); award positive-behavior stars across 7 categories (daily cap of 5 stars per student); create, edit, close, and review home-learning missions; submit daily activity reports (homework, focus, participation); download curriculum; post section announcements. |
| **Parent** | View children's profiles and enrollment details; track attendance and daily activity reports; receive and manage notifications; submit home-learning missions; view stars, attendance/on-time streaks, and 15 unlockable badges; customize a monthly **Growth Garden** (`flower`, `tree`, or `rocket` theme). |
| **Public & Auth** | Public landing page, portal selector, and self-service student registration with automatic section placement; sign-in via email or `user_code`; **Quick Demo Login** for Parent, Teacher, and Admin portals; profile management; forced password change on first login. |

---

## Tech Stack

- **Backend:** FastAPI, Uvicorn, SQLAlchemy 2.0, `psycopg` 3, Pydantic, `python-dotenv`
- **Security:** PBKDF2-SHA256 (`600,000` rounds) & `bcrypt` password verification, HS256 JWT bearer authentication, role-based access control
- **Database:** PostgreSQL (17 tables with composite foreign keys, partial unique indexes, and seeded badge definitions)
- **Frontend:** Vanilla HTML5, CSS3, and ES6+ JavaScript modules served via FastAPI `StaticFiles`

---

## Project Structure

```text
.
├── README.md                              # Project overview & quickstart
├── PROJECT_GUIDE.md                       # Complete architecture, API & schema reference
├── backend/
│   ├── requirements.txt                   # Python dependencies
│   ├── database/
│   │   ├── database.py                    # SQLAlchemy engine & .env configuration loader
│   │   └── database.sql                   # PostgreSQL DDL (17 tables + 15 badge seeds)
│   └── app/
│       ├── main.py                        # FastAPI app, /api/v1 routers, HTML routes, /health
│       ├── settings.py                    # JWT secret & token expiration settings
│       ├── db.py                          # Database session dependency
│       ├── dependencies.py                # Auth & role guards (AdminUser, TeacherUser, ParentUser)
│       ├── security.py                    # Password hashing & JWT token utilities
│       ├── api/                           # Route handlers (auth, profiles, staff, students, academics, attendance, features, missions, rewards)
│       ├── model/                         # SQLAlchemy ORM models
│       ├── schemas/                       # Pydantic validation & serialization schemas
│       └── service/                       # Domain logic (accounts, access control, rewards, badges, garden)
└── frontend/
    ├── HomePage/                          # Landing page, portal selector, sign-in (with Demo Login), public registration
    ├── admin/                             # Administrator Portal
    ├── teacher/                           # Teacher Portal
    ├── parent/                            # Parent Portal
    └── shared/                            # Shared API client, styles, attendance, rewards, missions & garden modules
```

---

## Getting Started

### 1. Prerequisites
- **Python 3.10+**
- **PostgreSQL 14+** (local instance or hosted, e.g., Supabase)

### 2. Installation
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
```

### 3. Database Setup
Execute [`backend/database/database.sql`](backend/database/database.sql) against your PostgreSQL database to create all 17 tables, constraints, indexes, and seed badge definitions.

### 4. Environment Configuration
Create a `.env` file in the repository root:

```env
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/DB_NAME
JWT_SECRET=replace-with-a-long-random-secret-key
ACCESS_TOKEN_MINUTES=30
```

### 5. Run the Server
```powershell
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

---

## Application URLs

| Page / Endpoint | URL |
| :--- | :--- |
| **Landing Page** | http://127.0.0.1:8000/ |
| **Portal Selector** | http://127.0.0.1:8000/portal.html |
| **Sign In (with Quick Demo Login)** | http://127.0.0.1:8000/signin |
| **Public Student Registration** | http://127.0.0.1:8000/register |
| **Interactive API Docs (Swagger)** | http://127.0.0.1:8000/docs |
| **Health Check** | http://127.0.0.1:8000/health |

---

## Documentation

For the full file-by-file breakdown, all `/api/v1` endpoints, database schema details, and initial admin bootstrap instructions, see [`PROJECT_GUIDE.md`](PROJECT_GUIDE.md).
