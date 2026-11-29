-- Migration 003: Stars & Badges, Growth Garden, Home-Learning Missions

-- ===== HOME MISSIONS =====
CREATE TABLE home_missions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    section_id BIGINT NOT NULL,
    academic_year_id BIGINT NOT NULL,
    title VARCHAR(150) NOT NULL,
    instructions TEXT NOT NULL,
    star_reward SMALLINT NOT NULL DEFAULT 2 CHECK (star_reward BETWEEN 1 AND 3),
    start_date DATE NOT NULL,
    due_date DATE NOT NULL,
    requires_review BOOLEAN NOT NULL DEFAULT TRUE,
    status VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'closed')),
    created_by_user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (due_date >= start_date),
    FOREIGN KEY (section_id, academic_year_id)
        REFERENCES sections(id, academic_year_id) ON DELETE RESTRICT
);
CREATE INDEX idx_home_missions_section ON home_missions(section_id, due_date DESC);

CREATE TABLE mission_submissions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    mission_id BIGINT NOT NULL REFERENCES home_missions(id) ON DELETE CASCADE,
    enrollment_id BIGINT NOT NULL REFERENCES student_enrollments(id) ON DELETE RESTRICT,
    status VARCHAR(20) NOT NULL DEFAULT 'done' CHECK (status IN ('done', 'approved', 'redo')),
    parent_note VARCHAR(500),
    submitted_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reviewed_by_user_id BIGINT REFERENCES users(id) ON DELETE RESTRICT,
    reviewed_at TIMESTAMPTZ,
    teacher_feedback VARCHAR(255),
    UNIQUE (mission_id, enrollment_id)
);
CREATE INDEX idx_mission_submissions_enrollment ON mission_submissions(enrollment_id);

-- ===== STARS =====
CREATE TABLE star_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    enrollment_id BIGINT NOT NULL,
    academic_year_id BIGINT NOT NULL,
    section_id BIGINT NOT NULL,
    category VARCHAR(30) NOT NULL CHECK (category IN
        ('kindness','sharing','listening','tidy_up','effort','teamwork','good_behavior','home_mission')),
    points SMALLINT NOT NULL DEFAULT 1 CHECK (points BETWEEN 1 AND 3),
    note VARCHAR(255),
    awarded_on DATE NOT NULL DEFAULT CURRENT_DATE,
    source VARCHAR(20) NOT NULL DEFAULT 'teacher' CHECK (source IN ('teacher', 'mission')),
    mission_submission_id BIGINT UNIQUE REFERENCES mission_submissions(id) ON DELETE SET NULL,
    awarded_by_user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    voided_at TIMESTAMPTZ,
    voided_by_user_id BIGINT REFERENCES users(id) ON DELETE RESTRICT,
    void_reason VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (enrollment_id, academic_year_id)
        REFERENCES student_enrollments(id, academic_year_id) ON DELETE RESTRICT,
    FOREIGN KEY (section_id, academic_year_id)
        REFERENCES sections(id, academic_year_id) ON DELETE RESTRICT,
    CHECK ((voided_at IS NULL) = (voided_by_user_id IS NULL))
);
CREATE INDEX idx_star_events_enrollment_date ON star_events(enrollment_id, awarded_on);
CREATE INDEX idx_star_events_section_date ON star_events(section_id, awarded_on);

-- ===== BADGES =====
CREATE TABLE badge_definitions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(80) NOT NULL,
    description VARCHAR(255) NOT NULL,
    icon VARCHAR(16) NOT NULL,
    rule_type VARCHAR(30) NOT NULL CHECK (rule_type IN
        ('total_stars','category_stars','attendance_streak','ontime_streak','missions_approved','garden_full')),
    threshold INTEGER NOT NULL CHECK (threshold > 0),
    category VARCHAR(30),
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE student_badges (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    enrollment_id BIGINT NOT NULL,
    academic_year_id BIGINT NOT NULL,
    badge_id BIGINT NOT NULL REFERENCES badge_definitions(id) ON DELETE RESTRICT,
    earned_on DATE NOT NULL DEFAULT CURRENT_DATE,
    UNIQUE (enrollment_id, badge_id),
    FOREIGN KEY (enrollment_id, academic_year_id)
        REFERENCES student_enrollments(id, academic_year_id) ON DELETE RESTRICT
);

-- ===== GARDEN (only the child's chosen theme is stored; stage is computed) =====
CREATE TABLE student_garden (
    student_id BIGINT PRIMARY KEY REFERENCES students(id) ON DELETE CASCADE,
    theme VARCHAR(20) NOT NULL DEFAULT 'flower' CHECK (theme IN ('flower', 'tree', 'rocket')),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ===== NOTIFICATIONS: allow the two new source types =====
ALTER TABLE notifications DROP CONSTRAINT notifications_source_type_check;
ALTER TABLE notifications ADD CONSTRAINT notifications_source_type_check
    CHECK (source_type IN ('announcement', 'meeting', 'mission', 'badge'));

-- ===== SEED BADGE DEFINITIONS =====
INSERT INTO badge_definitions (code, name, description, icon, rule_type, threshold, category, sort_order)
VALUES
    ('first_star',        'First Star',       'Earned your very first star!',                  '⭐', 'total_stars',       1,  NULL,        10),
    ('star_collector_10', 'Star Collector',   'Collected 10 stars this year!',                 '🌟', 'total_stars',       10, NULL,        20),
    ('star_collector_25', 'Star Champion',    'Collected 25 stars this year!',                 '🏅', 'total_stars',       25, NULL,        30),
    ('star_collector_50', 'Super Star',       'Collected 50 stars this year!',                 '🏆', 'total_stars',       50, NULL,        40),
    ('streak_5',          '5-Day Streak',     'Attended 5 school days in a row!',              '🔥', 'attendance_streak', 5,  NULL,        50),
    ('streak_10',         '10-Day Streak',    'Attended 10 school days in a row!',             '🚀', 'attendance_streak', 10, NULL,        60),
    ('streak_20',         '20-Day Streak',    'Attended 20 school days in a row!',             '🌈', 'attendance_streak', 20, NULL,        70),
    ('on_time_hero',      'On-Time Hero',     'Arrived on time for 10 school days in a row!',  '⏰', 'ontime_streak',     10, NULL,        80),
    ('kind_heart',        'Kind Heart',       'Earned 10 stars for kindness!',                 '💖', 'category_stars',    10, 'kindness',  90),
    ('super_sharer',      'Super Sharer',     'Earned 10 stars for sharing!',                  '🤝', 'category_stars',    10, 'sharing',   100),
    ('good_listener',     'Good Listener',    'Earned 10 stars for listening!',                '👂', 'category_stars',    10, 'listening', 110),
    ('tidy_helper',       'Tidy Helper',      'Earned 10 stars for tidying up!',               '🧹', 'category_stars',    10, 'tidy_up',   120),
    ('mission_starter',   'Mission Starter',  'Completed your first home-learning mission!',   '🎯', 'missions_approved', 1,  NULL,        130),
    ('mission_master',    'Mission Master',   'Completed 5 home-learning missions!',           '🧭', 'missions_approved', 5,  NULL,        140),
    ('garden_bloom',      'Garden Bloom',     'Grew your monthly garden to the fullest stage!','🌸', 'garden_full',       1,  NULL,        150)
ON CONFLICT (code) DO NOTHING;
