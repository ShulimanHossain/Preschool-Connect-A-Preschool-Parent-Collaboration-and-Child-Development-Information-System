from datetime import date, datetime, timezone

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from backend.app.dependencies import AdminUser, CurrentUser, Db
from backend.app.model import (AcademicYear, Class, EnrollmentSectionHistory, Parent, Section, Student,
                               StudentEnrollment, Teacher, TeacherAssignment, User)
from backend.app.schemas.api import (AcademicYearInput, AcademicYearRead, AssignmentInput, AssignmentRead,
                                     ClassInput, ClassRead, CompleteEnrollmentInput, EnrollmentHistoryRead,
                                     EnrollmentInput, EnrollmentRead, PublicEnrollmentInput, SectionInput, SectionMove,
                                     SectionRead)
from backend.app.security import hash_password
from backend.app.service.accounts import create_student_user, make_user_code, temporary_password

router = APIRouter(tags=["academic management"])


def commit_or_conflict(db, message):
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, message) from exc


@router.get("/academic-years", response_model=list[AcademicYearRead])
def list_years(user: CurrentUser, db: Db):
    return db.scalars(select(AcademicYear).order_by(AcademicYear.start_date.desc())).all()


@router.post("/academic-years", response_model=AcademicYearRead, status_code=201)
def create_year(data: AcademicYearInput, user: AdminUser, db: Db):
    row = AcademicYear(**data.model_dump()); db.add(row); commit_or_conflict(db, "Academic year name already exists or another year is active")
    db.refresh(row); return row


@router.put("/academic-years/{year_id}", response_model=AcademicYearRead)
def update_year(year_id: int, data: AcademicYearInput, user: AdminUser, db: Db):
    row = db.get(AcademicYear, year_id)
    if row is None: raise HTTPException(404, "Academic year not found")
    for key, value in data.model_dump().items(): setattr(row, key, value)
    row.updated_at = datetime.now(timezone.utc)
    commit_or_conflict(db, "Academic year update conflicts with existing records or active year")
    db.refresh(row); return row


@router.get("/classes", response_model=list[ClassRead])
def list_classes(user: CurrentUser, db: Db, academic_year_id: int | None = None):
    q = select(Class)
    if academic_year_id: q = q.where(Class.academic_year_id == academic_year_id)
    return db.scalars(q.order_by(Class.academic_year_id, Class.class_name)).all()


@router.post("/classes", response_model=ClassRead, status_code=201)
def create_class(data: ClassInput, user: AdminUser, db: Db):
    if db.get(AcademicYear, data.academic_year_id) is None: raise HTTPException(404, "Academic year not found")
    row = Class(**data.model_dump()); db.add(row); commit_or_conflict(db, "Class already exists in this academic year")
    db.refresh(row); return row


@router.put("/classes/{class_id}", response_model=ClassRead)
def update_class(class_id: int, data: ClassInput, user: AdminUser, db: Db):
    row = db.get(Class, class_id)
    if row is None: raise HTTPException(404, "Class not found")
    if db.get(AcademicYear, data.academic_year_id) is None: raise HTTPException(404, "Academic year not found")
    for key, value in data.model_dump().items(): setattr(row, key, value)
    row.updated_at = datetime.now(timezone.utc)
    commit_or_conflict(db, "Class update conflicts with an existing section")
    db.refresh(row); return row


@router.get("/sections", response_model=list[SectionRead])
def list_sections(user: CurrentUser, db: Db, academic_year_id: int | None = None, class_id: int | None = None):
    q = select(Section)
    if academic_year_id: q = q.where(Section.academic_year_id == academic_year_id)
    if class_id: q = q.where(Section.class_id == class_id)
    if user.role == "teacher":
        teacher = db.scalar(select(Teacher).where(Teacher.user_id == user.id))
        q = q.join(TeacherAssignment, TeacherAssignment.section_id == Section.id).where(TeacherAssignment.teacher_id == teacher.id, TeacherAssignment.ended_at.is_(None))
    elif user.role == "parent":
        parent = db.scalar(select(Parent).where(Parent.user_id == user.id))
        q = q.where(Section.id.in_(select(StudentEnrollment.section_id).join(Student, Student.id == StudentEnrollment.student_id)
                                     .where(Student.parent_id == parent.id)))
    return db.scalars(q.order_by(Section.academic_year_id, Section.class_id, Section.section_name)).all()


@router.post("/sections", response_model=SectionRead, status_code=201)
def create_section(data: SectionInput, user: AdminUser, db: Db):
    klass = db.get(Class, data.class_id)
    if klass is None or klass.academic_year_id != data.academic_year_id: raise HTTPException(422, "Class must belong to the selected academic year")
    teacher = None
    if data.teacher_id is not None:
        teacher = db.get(Teacher, data.teacher_id)
        if teacher is None or not db.get(User, teacher.user_id).is_active: raise HTTPException(404, "Active teacher not found")
        active_assignment = db.scalar(select(TeacherAssignment.id).where(TeacherAssignment.teacher_id == teacher.id, TeacherAssignment.ended_at.is_(None)))
        if active_assignment: raise HTTPException(409, "Teacher already has an active section assignment")
    row = Section(**data.model_dump(exclude={"teacher_id"})); db.add(row)
    try:
        db.flush()
        if teacher is not None:
            db.add(TeacherAssignment(teacher_id=teacher.id, section_id=row.id, assigned_by_user_id=user.id))
        db.commit()
    except IntegrityError as exc:
        db.rollback(); raise HTTPException(409, "Section or teacher assignment conflicts with existing data") from exc
    db.refresh(row); return row


@router.get("/sections/{section_id}/details")
def section_details(section_id: int, user: AdminUser, db: Db):
    section = db.get(Section, section_id)
    if section is None:
        raise HTTPException(404, "Section not found")
    klass = db.get(Class, section.class_id)
    year = db.get(AcademicYear, section.academic_year_id)

    active_assignment = db.scalar(
        select(TeacherAssignment).where(TeacherAssignment.section_id == section_id, TeacherAssignment.ended_at.is_(None))
    )
    assigned_teacher = None
    if active_assignment is not None:
        teacher = db.get(Teacher, active_assignment.teacher_id)
        teacher_user = db.get(User, teacher.user_id) if teacher else None
        if teacher and teacher_user:
            assigned_teacher = {
                "id": teacher.id,
                "user_id": teacher.user_id,
                "user_code": teacher_user.user_code,
                "full_name": teacher.full_name,
                "phone": teacher.phone,
                "email": teacher_user.email,
            }

    from sqlalchemy.orm import aliased
    StudentUser = aliased(User)
    ParentUser = aliased(User)
    rows = db.execute(
        select(StudentEnrollment, Student, StudentUser, Parent, ParentUser)
        .join(Student, Student.id == StudentEnrollment.student_id)
        .outerjoin(StudentUser, StudentUser.id == Student.user_id)
        .join(Parent, Parent.id == Student.parent_id)
        .join(ParentUser, ParentUser.id == Parent.user_id)
        .where(StudentEnrollment.section_id == section_id, StudentEnrollment.status == "active")
        .order_by(Student.full_name)
    ).all()

    students = [
        {
            "id": student.id,
            "user_id": student.user_id,
            "student_user_code": student_user.user_code if student_user else None,
            "full_name": student.full_name,
            "date_of_birth": student.date_of_birth,
            "admission_date": student.admission_date,
            "parent_name": parent.full_name,
            "parent_user_code": parent_user.user_code,
            "parent_phone": parent.phone,
            "enrollment_id": enrollment.id,
            "enrollment_date": enrollment.enrollment_date,
        }
        for enrollment, student, student_user, parent, parent_user in rows
    ]

    return {
        "section": SectionRead.model_validate(section),
        "class_name": klass.class_name if klass else "",
        "year_name": year.year_name if year else "",
        "total_students": len(students),
        "assigned_teacher": assigned_teacher,
        "students": students,
    }


@router.put("/sections/{section_id}", response_model=SectionRead)
def update_section(section_id: int, data: SectionInput, user: AdminUser, db: Db):
    row = db.scalar(select(Section).where(Section.id == section_id).with_for_update())
    if row is None: raise HTTPException(404, "Section not found")
    klass = db.get(Class, data.class_id)
    if klass is None or klass.academic_year_id != data.academic_year_id: raise HTTPException(422, "Class must belong to the selected academic year")
    enrolled = db.scalar(select(func.count()).select_from(StudentEnrollment).where(StudentEnrollment.section_id == row.id, StudentEnrollment.status == "active")) or 0
    if data.capacity < enrolled: raise HTTPException(409, "Capacity cannot be lower than current active enrollment")
    current = db.scalar(select(TeacherAssignment).where(TeacherAssignment.section_id == section_id, TeacherAssignment.ended_at.is_(None)))
    if data.teacher_id is not None:
        if current is None or current.teacher_id != data.teacher_id:
            assign_teacher(section_id, AssignmentInput(teacher_id=data.teacher_id), user, db)
            row = db.get(Section, section_id)
    elif current is not None:
        current.ended_at = datetime.now(timezone.utc)
        current.ended_by_user_id = user.id
    for key, value in data.model_dump(exclude={"teacher_id"}).items(): setattr(row, key, value)
    row.updated_at = datetime.now(timezone.utc)
    commit_or_conflict(db, "Section update conflicts with existing records")
    db.refresh(row); return row


def ensure_capacity(db, section_id: int):
    section = db.scalar(select(Section).where(Section.id == section_id).with_for_update())
    if section is None: raise HTTPException(404, "Section not found")
    count = db.scalar(select(func.count()).select_from(StudentEnrollment).where(StudentEnrollment.section_id == section_id, StudentEnrollment.status == "active")) or 0
    if count >= section.capacity: raise HTTPException(409, "Section has reached its capacity")
    return section


@router.get("/enrollments", response_model=list[EnrollmentRead])
def list_enrollments(user: CurrentUser, db: Db, academic_year_id: int | None = None, class_id: int | None = None, section_id: int | None = None):
    q = select(StudentEnrollment)
    if academic_year_id: q = q.where(StudentEnrollment.academic_year_id == academic_year_id)
    if class_id: q = q.join(Section, Section.id == StudentEnrollment.section_id).where(Section.class_id == class_id)
    if section_id: q = q.where(StudentEnrollment.section_id == section_id)
    if user.role == "parent":
        parent = db.scalar(select(Parent).where(Parent.user_id == user.id)); q = q.join(Student).where(Student.parent_id == parent.id)
    elif user.role == "teacher":
        teacher = db.scalar(select(Teacher).where(Teacher.user_id == user.id))
        q = q.join(TeacherAssignment, TeacherAssignment.section_id == StudentEnrollment.section_id).where(TeacherAssignment.teacher_id == teacher.id, TeacherAssignment.ended_at.is_(None))
    return db.scalars(q.order_by(StudentEnrollment.academic_year_id.desc(), StudentEnrollment.id)).unique().all()


@router.post("/enrollments", response_model=EnrollmentRead, status_code=201)
def create_enrollment(data: EnrollmentInput, user: AdminUser, db: Db):
    if db.get(Student, data.student_id) is None: raise HTTPException(404, "Student not found")
    section = ensure_capacity(db, data.section_id)
    if section.academic_year_id != data.academic_year_id: raise HTTPException(422, "Section does not belong to selected academic year")
    row = StudentEnrollment(**data.model_dump()); db.add(row)
    try:
        db.flush()
        db.add(EnrollmentSectionHistory(enrollment_id=row.id, academic_year_id=row.academic_year_id, from_section_id=None,
                                        to_section_id=row.section_id, changed_by_user_id=user.id, change_reason="Initial enrollment"))
        db.commit()
    except IntegrityError as exc:
        db.rollback(); raise HTTPException(409, "Student already has an enrollment in this academic year") from exc
    db.refresh(row); return row


def _run_complete_enrollment(db: Db, data, section: Section, changed_by_user_id: int | None, status_value: str = "active"):
    parent_created = False
    temp_password = None
    try:
        if data.student_id is not None:
            student = db.get(Student, data.student_id)
            if student is None:
                raise HTTPException(404, "Student not found")
            parent = db.get(Parent, student.parent_id)
            account = db.get(User, parent.user_id)
            student_account = db.get(User, student.user_id) if student.user_id else None
        else:
            if data.student is None:
                raise HTTPException(422, "Student information is required")
            if data.parent_id is not None:
                parent = db.get(Parent, data.parent_id)
                if parent is None:
                    raise HTTPException(404, "Parent not found")
                account = db.get(User, parent.user_id)
            else:
                if data.parent is None:
                    raise HTTPException(422, "Parent information is required")
                existing_email = db.scalar(select(User.id).where(User.email == data.parent.email))
                if existing_email is not None:
                    raise HTTPException(409, "An account with this email already exists")
                temp_password = temporary_password()
                account = User(
                    user_code=make_user_code(db, "parent"),
                    email=data.parent.email,
                    password_hash=hash_password(temp_password),
                    role="parent",
                    must_change_password=True,
                )
                db.add(account)
                db.flush()
                parent = Parent(
                    user_id=account.id,
                    full_name=data.parent.full_name.strip(),
                    phone=data.parent.phone,
                )
                db.add(parent)
                db.flush()
                parent_created = True

            student_account = create_student_user(db)
            student = Student(
                user_id=student_account.id,
                parent_id=parent.id,
                full_name=data.student.full_name.strip(),
                date_of_birth=data.student.date_of_birth,
                admission_date=data.student.admission_date,
                is_active=True,
            )
            db.add(student)
            db.flush()

        enrollment = StudentEnrollment(
            student_id=student.id,
            academic_year_id=data.academic_year_id,
            section_id=section.id,
            enrollment_date=data.enrollment_date,
            status=status_value,
        )
        db.add(enrollment)
        db.flush()
        db.add(EnrollmentSectionHistory(
            enrollment_id=enrollment.id,
            academic_year_id=enrollment.academic_year_id,
            from_section_id=None,
            to_section_id=enrollment.section_id,
            changed_by_user_id=changed_by_user_id,
            change_reason="Initial enrollment",
        ))
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Student already has an enrollment in this academic year or email already exists") from exc

    db.refresh(enrollment)
    db.refresh(student)
    db.refresh(parent)
    db.refresh(account)
    klass = db.get(Class, section.class_id)
    year = db.get(AcademicYear, section.academic_year_id)
    return {
        "enrollment": EnrollmentRead.model_validate(enrollment),
        "student_id": student.id,
        "student_user_id": student.user_id,
        "student_user_code": student_account.user_code if student_account else None,
        "student_created": data.student_id is None,
        "student_name": student.full_name,
        "student_dob": student.date_of_birth,
        "admission_date": student.admission_date,
        "parent_id": parent.id,
        "parent_name": parent.full_name,
        "parent_phone": parent.phone,
        "parent_created": parent_created,
        "user_code": account.user_code,
        "email": account.email,
        "temporary_password": temp_password,
        "section_name": section.section_name,
        "class_name": klass.class_name if klass else "",
        "year_name": year.year_name if year else "",
    }


@router.post("/enrollments/complete", status_code=201)
def create_complete_enrollment(data: CompleteEnrollmentInput, user: AdminUser, db: Db):
    section = ensure_capacity(db, data.section_id)
    if section.academic_year_id != data.academic_year_id:
        raise HTTPException(422, "Section does not belong to selected academic year")
    return _run_complete_enrollment(db, data, section, user.id, data.status)


@router.get("/public/enrollment-options")
def public_enrollment_options(db: Db):
    years = db.scalars(
        select(AcademicYear).where(AcademicYear.status.in_(["active", "upcoming"])).order_by(AcademicYear.start_date.desc())
    ).all()
    classes = db.scalars(
        select(Class).where(Class.is_active.is_(True)).order_by(Class.academic_year_id, Class.class_name)
    ).all()
    return {
        "years": [AcademicYearRead.model_validate(y) for y in years],
        "classes": [ClassRead.model_validate(c) for c in classes],
    }


@router.get("/public/parents/lookup")
def public_lookup_parent(db: Db, q: str = Query(min_length=1)):
    from sqlalchemy import or_
    term = q.strip()
    row = db.execute(
        select(Parent, User).join(User, User.id == Parent.user_id).where(
            User.role == "parent",
            User.is_active.is_(True),
            or_(User.user_code == term.upper(), func.lower(User.email) == term.lower()),
        )
    ).first()
    if row is None:
        raise HTTPException(404, "Parent not found")
    parent, account = row
    return {
        "id": parent.id,
        "user_code": account.user_code,
        "full_name": parent.full_name,
        "email": account.email,
        "phone": parent.phone,
    }


@router.get("/public/students/lookup")
def public_lookup_student(db: Db, q: str = Query(min_length=1)):
    from sqlalchemy.orm import aliased
    term = q.strip().upper()
    StudentUser = aliased(User)
    ParentUser = aliased(User)
    row = db.execute(
        select(Student, StudentUser, Parent, ParentUser)
        .join(StudentUser, StudentUser.id == Student.user_id)
        .join(Parent, Parent.id == Student.parent_id)
        .join(ParentUser, ParentUser.id == Parent.user_id)
        .where(StudentUser.user_code == term)
    ).first()
    if row is None:
        raise HTTPException(404, "Student not found")
    student, student_user, parent, parent_user = row
    return {
        "id": student.id,
        "student_user_code": student_user.user_code,
        "full_name": student.full_name,
        "date_of_birth": student.date_of_birth,
        "admission_date": student.admission_date,
        "parent_id": parent.id,
        "parent_user_code": parent_user.user_code,
        "parent_name": parent.full_name,
        "parent_email": parent_user.email,
        "parent_phone": parent.phone,
    }


@router.post("/public/enrollments/register", status_code=201)
def public_register_enrollment(data: PublicEnrollmentInput, db: Db):
    klass = db.get(Class, data.class_id)
    if klass is None or klass.academic_year_id != data.academic_year_id or not klass.is_active:
        raise HTTPException(422, "Selected class is not available in this academic year")
    sections = db.scalars(
        select(Section)
        .where(Section.academic_year_id == data.academic_year_id, Section.class_id == data.class_id)
        .order_by(Section.id.asc(), Section.section_name.asc())
        .with_for_update()
    ).all()
    if not sections:
        raise HTTPException(409, "No sections are configured for this class yet")

    chosen_section = None
    for sec in sections:
        count = db.scalar(
            select(func.count()).select_from(StudentEnrollment).where(
                StudentEnrollment.section_id == sec.id,
                StudentEnrollment.status == "active",
            )
        ) or 0
        if count < sec.capacity:
            chosen_section = sec
            break

    if chosen_section is None:
        raise HTTPException(409, "All sections in this class are currently full")

    return _run_complete_enrollment(db, data, chosen_section, changed_by_user_id=None, status_value="active")


@router.post("/enrollments/{enrollment_id}/move", response_model=EnrollmentRead)
def move_enrollment(enrollment_id: int, data: SectionMove, user: AdminUser, db: Db):
    row = db.scalar(select(StudentEnrollment).where(StudentEnrollment.id == enrollment_id).with_for_update())
    if row is None: raise HTTPException(404, "Enrollment not found")
    if row.section_id == data.section_id: raise HTTPException(422, "Student is already in that section")
    section = ensure_capacity(db, data.section_id)
    if section.academic_year_id != row.academic_year_id: raise HTTPException(422, "Destination section must be in the enrollment academic year")
    old = row.section_id; row.section_id = data.section_id; row.updated_at = datetime.now(timezone.utc)
    db.add(EnrollmentSectionHistory(enrollment_id=row.id, academic_year_id=row.academic_year_id, from_section_id=old,
                                    to_section_id=data.section_id, changed_by_user_id=user.id, change_reason=data.change_reason))
    db.commit(); db.refresh(row); return row


@router.get("/enrollments/{enrollment_id}/history", response_model=list[EnrollmentHistoryRead])
def enrollment_history(enrollment_id: int, user: CurrentUser, db: Db):
    enrollment = db.get(StudentEnrollment, enrollment_id)
    if enrollment is None: raise HTTPException(404, "Enrollment not found")
    if user.role == "parent":
        parent = db.scalar(select(Parent).where(Parent.user_id == user.id))
        if db.get(Student, enrollment.student_id).parent_id != parent.id: raise HTTPException(404, "Enrollment not found")
    if user.role == "teacher":
        teacher = db.scalar(select(Teacher).where(Teacher.user_id == user.id))
        allowed = db.scalar(select(TeacherAssignment.id).where(TeacherAssignment.teacher_id == teacher.id, TeacherAssignment.section_id == enrollment.section_id, TeacherAssignment.ended_at.is_(None)))
        if allowed is None: raise HTTPException(403, "Enrollment is outside your assigned section")
    return db.scalars(select(EnrollmentSectionHistory).where(EnrollmentSectionHistory.enrollment_id == enrollment_id).order_by(EnrollmentSectionHistory.changed_at)).all()


@router.get("/teacher-assignments", response_model=list[AssignmentRead])
def list_assignments(user: CurrentUser, db: Db, active_only: bool = False):
    q = select(TeacherAssignment)
    if user.role == "teacher":
        teacher = db.scalar(select(Teacher).where(Teacher.user_id == user.id)); q = q.where(TeacherAssignment.teacher_id == teacher.id)
    elif user.role != "admin":
        raise HTTPException(403, "Teacher assignments are unavailable to this account")
    if active_only: q = q.where(TeacherAssignment.ended_at.is_(None))
    return db.scalars(q.order_by(TeacherAssignment.assigned_at.desc())).all()


@router.put("/sections/{section_id}/teacher", response_model=AssignmentRead)
def assign_teacher(section_id: int, data: AssignmentInput, user: AdminUser, db: Db):
    if db.get(Section, section_id) is None: raise HTTPException(404, "Section not found")
    teacher = db.get(Teacher, data.teacher_id)
    if teacher is None: raise HTTPException(404, "Teacher not found")
    teacher_user = db.get(User, teacher.user_id)
    if not teacher_user.is_active: raise HTTPException(409, "Inactive teachers cannot be assigned")
    now = datetime.now(timezone.utc)
    previous = db.scalar(select(TeacherAssignment).where(TeacherAssignment.section_id == section_id, TeacherAssignment.ended_at.is_(None)).with_for_update())
    occupied = db.scalar(select(TeacherAssignment).where(TeacherAssignment.teacher_id == teacher.id, TeacherAssignment.ended_at.is_(None)).with_for_update())
    if occupied and (previous is None or occupied.id != previous.id): raise HTTPException(409, "Teacher already has an active section assignment")
    if previous and previous.teacher_id == teacher.id: return previous
    if previous:
        previous.ended_at = now; previous.ended_by_user_id = user.id
        previous.change_reason = data.change_reason
    row = TeacherAssignment(teacher_id=teacher.id, section_id=section_id, assigned_by_user_id=user.id, change_reason=data.change_reason)
    db.add(row); commit_or_conflict(db, "Teacher or section already has an active assignment")
    db.refresh(row); return row
