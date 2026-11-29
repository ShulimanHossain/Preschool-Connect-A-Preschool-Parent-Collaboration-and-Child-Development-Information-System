from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, or_, select

from backend.app.dependencies import AdminUser, Db
from backend.app.model import Authority, Class, Parent, Section, Student, Teacher, TeacherAssignment, User
from backend.app.schemas.api import AccountCreate, AccountCreated, AccountUpdate, AdminAccountCreate, UserRead
from backend.app.security import hash_password
from backend.app.service.accounts import create_account

router = APIRouter(prefix="/accounts", tags=["user accounts"])


@router.post("/parents", response_model=AccountCreated, status_code=status.HTTP_201_CREATED)
def create_parent(data: AccountCreate, user: AdminUser, db: Db):
    account, profile, password = create_account(db, "parent", data)
    return {"user": account, "profile": profile, "temporary_password": password}


@router.post("/teachers", response_model=AccountCreated, status_code=status.HTTP_201_CREATED)
def create_teacher(data: AccountCreate, user: AdminUser, db: Db):
    account, profile, password = create_account(db, "teacher", data)
    return {"user": account, "profile": profile, "temporary_password": password}


@router.post("/admins", response_model=AccountCreated, status_code=status.HTTP_201_CREATED)
def create_admin(data: AdminAccountCreate, user: AdminUser, db: Db):
    account, profile, password = create_account(db, "admin", data)
    return {"user": account, "profile": profile, "temporary_password": password}


@router.get("", response_model=list[UserRead])
def list_accounts(user: AdminUser, db: Db):
    return db.scalars(select(User).order_by(User.role, User.user_code)).all()


@router.get("/search", response_model=list[UserRead])
def search_accounts(user: AdminUser, db: Db, q: str = Query(default="")):
    term = q.strip()
    if not term:
        return []
    conditions = [
        User.user_code == term.upper(),
        func.lower(User.email) == term.lower(),
        User.email.ilike(f"%{term}%"),
    ]
    return db.scalars(select(User).where(or_(*conditions)).order_by(User.role, User.user_code)).all()


@router.get("/parents")
def list_parents(user: AdminUser, db: Db):
    return db.scalars(select(Parent).order_by(Parent.full_name, Parent.id)).all()


@router.get("/parents/lookup")
def lookup_parent(user: AdminUser, db: Db, q: str = Query(min_length=1)):
    term = q.strip()
    conditions = [User.user_code == term.upper(), func.lower(User.email) == term.lower()]
    row = db.execute(select(Parent, User).join(User, User.id == Parent.user_id).where(or_(*conditions))).first()
    if row is None:
        raise HTTPException(404, "Parent not found")
    parent, account = row
    return {"id": parent.id, "user_id": account.id, "user_code": account.user_code,
            "full_name": parent.full_name, "email": account.email, "phone": parent.phone}


@router.get("/teachers")
def list_teachers(user: AdminUser, db: Db):
    return db.scalars(select(Teacher).order_by(Teacher.full_name, Teacher.id)).all()


@router.get("/teachers/details")
def list_teacher_details(user: AdminUser, db: Db, q: str = Query(default="")):
    term = q.strip()
    query = (
        select(Teacher, User, Section, Class)
        .join(User, User.id == Teacher.user_id)
        .outerjoin(
            TeacherAssignment,
            (TeacherAssignment.teacher_id == Teacher.id) & (TeacherAssignment.ended_at.is_(None)),
        )
        .outerjoin(Section, Section.id == TeacherAssignment.section_id)
        .outerjoin(Class, Class.id == Section.class_id)
    )
    if term:
        query = query.where(
            or_(
                User.user_code == term.upper(),
                func.lower(User.email) == term.lower(),
                User.email.ilike(f"%{term}%"),
                Teacher.full_name.ilike(f"%{term}%"),
            )
        )
    rows = db.execute(query.order_by(Teacher.full_name, User.user_code)).all()
    return [
        {
            "id": teacher.id,
            "user_id": account.id,
            "user_code": account.user_code,
            "full_name": teacher.full_name,
            "email": account.email,
            "phone": teacher.phone,
            "hire_date": teacher.hire_date,
            "is_active": account.is_active,
            "section_name": section.section_name if section else None,
            "class_name": klass.class_name if klass else None,
        }
        for teacher, account, section, klass in rows
    ]


@router.patch("/{user_id}", response_model=UserRead)
def update_account(user_id: int, data: AccountUpdate, user: AdminUser, db: Db):
    account = db.get(User, user_id)
    if account is None:
        raise HTTPException(404, "Account not found")
    changes = data.model_dump(exclude_unset=True)
    if "email" in changes and changes["email"] is not None:
        changes["email"] = changes["email"].strip().lower()
        account.email = changes.pop("email")
    if "is_active" in changes and changes["is_active"] is not None:
        if account.role == "teacher" and not changes["is_active"]:
            teacher = db.scalar(select(Teacher).where(Teacher.user_id == account.id))
            from backend.app.model import TeacherAssignment
            assigned = db.scalar(select(TeacherAssignment.id).where(TeacherAssignment.teacher_id == teacher.id, TeacherAssignment.ended_at.is_(None))) if teacher else None
            if assigned is not None:
                raise HTTPException(409, "Reassign the teacher's section before deactivating this account")
        account.is_active = changes.pop("is_active")
    profile_cls = {"parent": Parent, "teacher": Teacher, "admin": Authority, "student": Student}[account.role]
    profile = db.scalar(select(profile_cls).where(profile_cls.user_id == account.id)) if profile_cls else None
    profile_fields = {"parent": {"full_name", "phone"}, "teacher": {"full_name", "phone", "hire_date"},
                      "admin": {"full_name", "phone", "designation"}, "student": {"full_name"}}[account.role]
    invalid_fields = changes.keys() - profile_fields
    if invalid_fields:
        raise HTTPException(422, f"Fields are not valid for a {account.role} account: {', '.join(sorted(invalid_fields))}")
    if profile is None and changes.keys() & {"full_name", "phone", "hire_date", "designation"}:
        raise HTTPException(404, "Account profile not found")
    for key, value in changes.items():
        if value is not None or key in {"phone", "hire_date"}:
            setattr(profile, key, value) if profile is not None else None
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    account.updated_at = now
    if profile is not None:
        profile.updated_at = now
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(409, "Account update conflicts with existing data") from exc
    db.refresh(account)
    return account


@router.post("/{user_id}/reset-password")
def reset_password(user_id: int, user: AdminUser, db: Db):
    from backend.app.service.accounts import temporary_password
    account = db.get(User, user_id)
    if account is None:
        raise HTTPException(404, "Account not found")
    password = temporary_password()
    account.password_hash = hash_password(password)
    account.must_change_password = True
    db.commit()
    return {"email": account.email, "user_code": account.user_code, "temporary_password": password, "must_change_password": True}
