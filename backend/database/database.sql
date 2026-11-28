
-- 1. Shared login accounts for parents, teachers, and authorities.
CREATE TABLE users (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_code VARCHAR(40) NOT NULL UNIQUE,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL
        CHECK (role IN ('parent', 'teacher', 'admin', 'student')),
    must_change_password BOOLEAN NOT NULL DEFAULT TRUE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2. Parent profile.
CREATE TABLE parents (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL UNIQUE
        REFERENCES users(id) ON DELETE CASCADE,
    full_name VARCHAR(150) NOT NULL,
    phone VARCHAR(30),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3. Teacher profile.
CREATE TABLE teachers (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL UNIQUE
        REFERENCES users(id) ON DELETE CASCADE,
    full_name VARCHAR(150) NOT NULL,
    phone VARCHAR(30),
    hire_date DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 4. Administrator/management profile.
CREATE TABLE authorities (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL UNIQUE
        REFERENCES users(id) ON DELETE CASCADE,
    full_name VARCHAR(150) NOT NULL,
    phone VARCHAR(30),
    designation VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 5. Permanent child record.
CREATE TABLE students (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT UNIQUE
        REFERENCES users(id) ON DELETE CASCADE,
    parent_id BIGINT NOT NULL
        REFERENCES parents(id) ON DELETE RESTRICT,
    full_name VARCHAR(150) NOT NULL,
    date_of_birth DATE,
    admission_date DATE NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
-- =========================================
-- 1. ACADEMIC YEARS
-- =========================================

CREATE TABLE academic_years (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    year_name VARCHAR(20) NOT NULL UNIQUE,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'upcoming'
        CHECK (status IN ('upcoming', 'active', 'completed')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CHECK (end_date > start_date)
);

-- Only one active academic year at a time.
CREATE UNIQUE INDEX one_active_academic_year
ON academic_years (status)
WHERE status = 'active';


-- =========================================
-- 2. CLASSES
-- =========================================

CREATE TABLE classes (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    academic_year_id BIGINT NOT NULL REFERENCES academic_years(id) ON DELETE RESTRICT,
    class_name VARCHAR(100) NOT NULL,
    description TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (academic_year_id, class_name),
    UNIQUE (id, academic_year_id)
);


-- =========================================
-- 3. SECTIONS
-- =========================================

CREATE TABLE sections (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    academic_year_id BIGINT NOT NULL
        REFERENCES academic_years(id) ON DELETE RESTRICT,

    class_id BIGINT NOT NULL,

    section_name VARCHAR(50) NOT NULL,

    capacity INTEGER NOT NULL DEFAULT 15
        CHECK (capacity > 0),

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    UNIQUE (academic_year_id, class_id, section_name),

    -- A section's class must belong to the same academic year.
    FOREIGN KEY (class_id, academic_year_id)
        REFERENCES classes(id, academic_year_id)
        ON DELETE RESTRICT,

    -- Required for composite foreign keys.
    UNIQUE (id, academic_year_id)
);


-- =========================================
-- 4. STUDENT ENROLLMENTS
-- =========================================

CREATE TABLE student_enrollments (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    student_id BIGINT NOT NULL
        REFERENCES students(id) ON DELETE RESTRICT,

    academic_year_id BIGINT NOT NULL
        REFERENCES academic_years(id) ON DELETE RESTRICT,

    section_id BIGINT NOT NULL,

    enrollment_date DATE NOT NULL DEFAULT CURRENT_DATE,

    status VARCHAR(20) NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'completed', 'withdrawn')),

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    -- One enrollment per student in an academic year.
    UNIQUE (student_id, academic_year_id),

    -- Ensure the selected section belongs to the same academic year.
    FOREIGN KEY (section_id, academic_year_id)
        REFERENCES sections(id, academic_year_id)
        ON DELETE RESTRICT,

    -- Required for the history table's composite foreign key.
    UNIQUE (id, academic_year_id)
);


-- =========================================
-- 5. ENROLLMENT SECTION HISTORY
-- =========================================

CREATE TABLE enrollment_section_history (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    enrollment_id BIGINT NOT NULL,
    academic_year_id BIGINT NOT NULL,

    -- NULL means this is the student's initial section placement.
    from_section_id BIGINT,

    -- The section the student is moving into.
    to_section_id BIGINT NOT NULL,

    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    changed_by_user_id BIGINT
        REFERENCES users(id) ON DELETE RESTRICT,

    change_reason TEXT,

    -- Ensure the history belongs to the correct enrollment.
    FOREIGN KEY (enrollment_id, academic_year_id)
        REFERENCES student_enrollments(id, academic_year_id)
        ON DELETE RESTRICT,

    -- Both sections must belong to the same academic year.
    FOREIGN KEY (from_section_id, academic_year_id)
        REFERENCES sections(id, academic_year_id)
        ON DELETE RESTRICT,

    FOREIGN KEY (to_section_id, academic_year_id)
        REFERENCES sections(id, academic_year_id)
        ON DELETE RESTRICT,

    -- A transfer cannot be from a section to itself.
    CHECK (
        from_section_id IS NULL
        OR from_section_id <> to_section_id
    )
);


-- Useful indexes for frequently accessed records.
CREATE INDEX idx_sections_academic_year
ON sections(academic_year_id);

CREATE INDEX idx_enrollments_student
ON student_enrollments(student_id);

CREATE INDEX idx_enrollments_section
ON student_enrollments(section_id);

CREATE INDEX idx_enrollment_history_enrollment
ON enrollment_section_history(enrollment_id);


-- =========================================
-- TEACHER ASSIGNMENTS
-- =========================================

CREATE TABLE teacher_assignments (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    teacher_id BIGINT NOT NULL
        REFERENCES teachers(id) ON DELETE RESTRICT,

    section_id BIGINT NOT NULL
        REFERENCES sections(id) ON DELETE RESTRICT,

    assigned_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    ended_at TIMESTAMPTZ,

    assigned_by_user_id BIGINT
        REFERENCES users(id) ON DELETE RESTRICT,

    ended_by_user_id BIGINT
        REFERENCES users(id) ON DELETE RESTRICT,

    change_reason TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CHECK (
        ended_at IS NULL OR ended_at > assigned_at
    )
);


-- A section can have only one currently assigned teacher.
CREATE UNIQUE INDEX uq_active_teacher_per_section
ON teacher_assignments(section_id)
WHERE ended_at IS NULL;


-- A teacher can have only one currently assigned section.
CREATE UNIQUE INDEX uq_active_section_per_teacher
ON teacher_assignments(teacher_id)
WHERE ended_at IS NULL;


-- Indexes for searching assignment history.
CREATE INDEX idx_teacher_assignments_teacher
ON teacher_assignments(teacher_id);

CREATE INDEX idx_teacher_assignments_section
ON teacher_assignments(section_id);



-- =========================================
-- 1. ATTENDANCE
-- =========================================

CREATE TABLE attendance (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    enrollment_id BIGINT NOT NULL,
    academic_year_id BIGINT NOT NULL,

    -- Section where attendance was originally recorded.
    -- This remains unchanged after a student transfers.
    section_id BIGINT NOT NULL,

    attendance_date DATE NOT NULL,

    status VARCHAR(20) NOT NULL
        CHECK (status IN ('present', 'absent', 'late')),

    remarks TEXT,

    recorded_by_user_id BIGINT NOT NULL
        REFERENCES users(id) ON DELETE RESTRICT,

    last_modified_by_user_id BIGINT
        REFERENCES users(id) ON DELETE RESTRICT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    -- One attendance record per student enrollment per day.
    UNIQUE (enrollment_id, attendance_date),

    -- Ensure enrollment belongs to the specified academic year.
    FOREIGN KEY (enrollment_id, academic_year_id)
        REFERENCES student_enrollments(id, academic_year_id)
        ON DELETE RESTRICT,

    -- Ensure the recorded section belongs to that academic year.
    FOREIGN KEY (section_id, academic_year_id)
        REFERENCES sections(id, academic_year_id)
        ON DELETE RESTRICT
);


-- Useful for retrieving attendance for a section on a particular date.
CREATE INDEX idx_attendance_section_date
ON attendance(section_id, attendance_date);


-- =========================================
-- 2. ATTENDANCE AUDIT HISTORY
-- =========================================

CREATE TABLE attendance_audit (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    attendance_id BIGINT NOT NULL
        REFERENCES attendance(id) ON DELETE RESTRICT,

    action_type VARCHAR(20) NOT NULL
        CHECK (action_type IN ('created', 'updated')),

    old_status VARCHAR(20)
        CHECK (
            old_status IS NULL
            OR old_status IN ('present', 'absent', 'late')
        ),

    new_status VARCHAR(20) NOT NULL
        CHECK (new_status IN ('present', 'absent', 'late')),

    old_remarks TEXT,
    new_remarks TEXT,

    changed_by_user_id BIGINT NOT NULL
        REFERENCES users(id) ON DELETE RESTRICT,

    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CHECK (
        (action_type = 'created' AND old_status IS NULL)
        OR
        (action_type = 'updated' AND old_status IS NOT NULL)
    )
);


-- Useful for viewing the history of an attendance record.
CREATE INDEX idx_attendance_audit_attendance
ON attendance_audit(attendance_id);


-- =========================================
-- SCHOOL ACTIVITY AND COMMUNICATION FEATURES
-- =========================================

-- Daily reports submitted by a student's currently assigned teacher.
CREATE TABLE daily_activity_reports (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    enrollment_id BIGINT NOT NULL,
    academic_year_id BIGINT NOT NULL,
    section_id BIGINT NOT NULL,
    report_date DATE NOT NULL,
    homework_status VARCHAR(30) NOT NULL
        CHECK (homework_status IN ('completed', 'partial', 'not_completed', 'not_assigned')),
    focus_level VARCHAR(30) NOT NULL
        CHECK (focus_level IN ('excellent', 'good', 'needs_support')),
    participation VARCHAR(30) NOT NULL
        CHECK (participation IN ('active', 'moderate', 'quiet')),
    remarks TEXT,
    recorded_by_user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (enrollment_id, report_date),
    FOREIGN KEY (enrollment_id, academic_year_id)
        REFERENCES student_enrollments(id, academic_year_id) ON DELETE CASCADE,
    FOREIGN KEY (section_id, academic_year_id)
        REFERENCES sections(id, academic_year_id) ON DELETE RESTRICT
);
CREATE INDEX idx_activity_reports_date
    ON daily_activity_reports(report_date DESC);

-- One curriculum document per class and academic year.
CREATE TABLE curriculum_documents (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    class_id BIGINT NOT NULL,
    academic_year_id BIGINT NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    content_type VARCHAR(100) NOT NULL,
    storage_path VARCHAR(500) NOT NULL,
    uploaded_by_user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (class_id, academic_year_id),
    FOREIGN KEY (class_id, academic_year_id)
        REFERENCES classes(id, academic_year_id) ON DELETE CASCADE
);

-- Announcements may target the whole school, a class, or a section.
CREATE TABLE announcements (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    target_type VARCHAR(20) NOT NULL
        CHECK (target_type IN ('school', 'class', 'section')),
    target_id BIGINT,
    title VARCHAR(180) NOT NULL,
    body TEXT NOT NULL,
    created_by_user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_announcements_target
    ON announcements(target_type, target_id, created_at DESC);

-- Meetings may target a section or one parent profile.
CREATE TABLE meetings (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    target_type VARCHAR(20) NOT NULL
        CHECK (target_type IN ('section', 'parent')),
    target_id BIGINT NOT NULL,
    title VARCHAR(180) NOT NULL,
    details TEXT,
    scheduled_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'scheduled'
        CHECK (status IN ('scheduled', 'cancelled')),
    created_by_user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_meetings_target
    ON meetings(target_type, target_id, scheduled_at);

-- Notification records link a parent to an announcement or meeting.
CREATE TABLE notifications (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    parent_id BIGINT NOT NULL REFERENCES parents(id) ON DELETE CASCADE,
    source_type VARCHAR(20) NOT NULL
        CHECK (source_type IN ('announcement', 'meeting')),
    source_id BIGINT NOT NULL,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (parent_id, source_type, source_id)
);
CREATE INDEX idx_notifications_parent_unread
    ON notifications(parent_id, is_read, created_at DESC);

