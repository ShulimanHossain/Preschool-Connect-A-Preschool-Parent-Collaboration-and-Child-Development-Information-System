CREATE TABLE IF NOT EXISTS daily_activity_reports (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    enrollment_id BIGINT NOT NULL,
    academic_year_id BIGINT NOT NULL,
    section_id BIGINT NOT NULL,
    report_date DATE NOT NULL,
    homework_status VARCHAR(30) NOT NULL CHECK (homework_status IN ('completed','partial','not_completed','not_assigned')),
    focus_level VARCHAR(30) NOT NULL CHECK (focus_level IN ('excellent','good','needs_support')),
    participation VARCHAR(30) NOT NULL CHECK (participation IN ('active','moderate','quiet')),
    remarks TEXT,
    recorded_by_user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(enrollment_id, report_date),
    FOREIGN KEY(enrollment_id, academic_year_id) REFERENCES student_enrollments(id, academic_year_id) ON DELETE CASCADE,
    FOREIGN KEY(section_id, academic_year_id) REFERENCES sections(id, academic_year_id) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS idx_activity_reports_date ON daily_activity_reports(report_date DESC);

CREATE TABLE IF NOT EXISTS curriculum_documents (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    class_id BIGINT NOT NULL,
    academic_year_id BIGINT NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    content_type VARCHAR(100) NOT NULL,
    storage_path VARCHAR(500) NOT NULL,
    uploaded_by_user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(class_id, academic_year_id),
    FOREIGN KEY(class_id, academic_year_id) REFERENCES classes(id, academic_year_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS announcements (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    target_type VARCHAR(20) NOT NULL CHECK(target_type IN ('school','class','section')),
    target_id BIGINT,
    title VARCHAR(180) NOT NULL,
    body TEXT NOT NULL,
    created_by_user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_announcements_target ON announcements(target_type,target_id,created_at DESC);

CREATE TABLE IF NOT EXISTS meetings (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    target_type VARCHAR(20) NOT NULL CHECK(target_type IN ('section','parent')),
    target_id BIGINT NOT NULL,
    title VARCHAR(180) NOT NULL,
    details TEXT,
    scheduled_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'scheduled' CHECK(status IN ('scheduled','cancelled')),
    created_by_user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_meetings_target ON meetings(target_type,target_id,scheduled_at);

CREATE TABLE IF NOT EXISTS notifications (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    parent_id BIGINT NOT NULL REFERENCES parents(id) ON DELETE CASCADE,
    source_type VARCHAR(20) NOT NULL CHECK(source_type IN ('announcement','meeting')),
    source_id BIGINT NOT NULL,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(parent_id,source_type,source_id)
);
CREATE INDEX IF NOT EXISTS idx_notifications_parent_unread ON notifications(parent_id,is_read,created_at DESC);
