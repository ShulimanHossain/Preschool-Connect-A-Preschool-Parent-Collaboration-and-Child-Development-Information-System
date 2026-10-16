
-- 1. Shared login accounts for parents, teachers, and authorities.
CREATE TABLE users (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2. Parent profile.
CREATE TABLE student_parents (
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

-- 4. Administrator/management profile, separate from teachers.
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
    full_name VARCHAR(150) NOT NULL,
    date_of_birth DATE,
    admission_date DATE NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 6. Many-to-many relationship between parents and students.
CREATE TABLE student_parent_relationships (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL
        REFERENCES students(id) ON DELETE CASCADE,
    parent_id BIGINT NOT NULL
        REFERENCES student_parents(id) ON DELETE CASCADE,
    relationship_to_child VARCHAR(50),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_student_parent UNIQUE (student_id, parent_id)
);

-- 7. Academic years/sessions.
CREATE TABLE academic_sessions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_name VARCHAR(50) NOT NULL UNIQUE,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_session_dates CHECK (end_date >= start_date)
);

-- 8. One enrollment per student per academic session.
CREATE TABLE student_enrollments (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL
        REFERENCES students(id) ON DELETE RESTRICT,
    academic_session_id BIGINT NOT NULL
        REFERENCES academic_sessions(id) ON DELETE RESTRICT,
    enrollment_date DATE NOT NULL,
    end_date DATE,
    status VARCHAR(20) NOT NULL DEFAULT 'active',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_student_session UNIQUE (student_id, academic_session_id),
    CONSTRAINT chk_enrollment_status
        CHECK (status IN ('active', 'completed', 'withdrawn')),
    CONSTRAINT chk_enrollment_dates
        CHECK (end_date IS NULL OR end_date >= enrollment_date)
);

-- Helpful indexes for common relationship lookups.
CREATE INDEX idx_student_parent_relationships_parent_id
    ON student_parent_relationships(parent_id);
CREATE INDEX idx_student_enrollments_session_id
    ON student_enrollments(academic_session_id);









-- Create some data for testing--

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. Login accounts.
-- For existing emails, leave their current password_hash unchanged.
INSERT INTO users (email, password_hash)
VALUES
    ('admin@preschool.test',     crypt('Admin@123',   gen_salt('bf'))),
    ('teacher1@preschool.test',  crypt('Teacher@123', gen_salt('bf'))),
    ('teacher2@preschool.test',  crypt('Teacher@123', gen_salt('bf'))),
    ('parent1@preschool.test',   crypt('Parent@123',  gen_salt('bf'))),
    ('parent2@preschool.test',   crypt('Parent@123',  gen_salt('bf'))),
    ('parent3@preschool.test',   crypt('Parent@123',  gen_salt('bf')))
ON CONFLICT (email) DO NOTHING;

-- Update only known placeholder hashes left by the earlier seed file.
UPDATE users
SET password_hash = crypt('Admin@123', gen_salt('bf')),
    updated_at = CURRENT_TIMESTAMP
WHERE email = 'admin@preschool.test'
  AND password_hash = 'REPLACE_WITH_REAL_HASH_ADMIN';

UPDATE users
SET password_hash = crypt('Teacher@123', gen_salt('bf')),
    updated_at = CURRENT_TIMESTAMP
WHERE email IN ('teacher1@preschool.test', 'teacher2@preschool.test')
  AND password_hash = 'REPLACE_WITH_REAL_HASH_TEACHER';

UPDATE users
SET password_hash = crypt('Parent@123', gen_salt('bf')),
    updated_at = CURRENT_TIMESTAMP
WHERE email IN ('parent1@preschool.test', 'parent2@preschool.test', 'parent3@preschool.test')
  AND password_hash = 'REPLACE_WITH_REAL_HASH_PARENT';

-- 2. Staff and parent profiles.
INSERT INTO authorities (user_id, full_name, phone, designation)
SELECT u.id, v.full_name, v.phone, v.designation
FROM users u
JOIN (VALUES
    ('admin@preschool.test', 'Preschool Administrator', '+8801700000001', 'Administrator')
) AS v(email, full_name, phone, designation) ON v.email = u.email
ON CONFLICT (user_id) DO NOTHING;

INSERT INTO teachers (user_id, full_name, phone, hire_date)
SELECT u.id, v.full_name, v.phone, v.hire_date::date
FROM users u
JOIN (VALUES
    ('teacher1@preschool.test', 'Nusrat Jahan', '+8801700000002', '2024-01-10'),
    ('teacher2@preschool.test', 'Rahim Uddin',  '+8801700000003', '2024-02-15')
) AS v(email, full_name, phone, hire_date) ON v.email = u.email
ON CONFLICT (user_id) DO NOTHING;

INSERT INTO student_parents (user_id, full_name, phone)
SELECT u.id, v.full_name, v.phone
FROM users u
JOIN (VALUES
    ('parent1@preschool.test', 'Shuliman Hossain', '+8801700000011'),
    ('parent2@preschool.test', 'Farzana Ahmed',    '+8801700000012'),
    ('parent3@preschool.test', 'Imran Ahmed',      '+8801700000013')
) AS v(email, full_name, phone) ON v.email = u.email
ON CONFLICT (user_id) DO NOTHING;

-- 3. Permanent student records.
-- Match by full_name only for these known development seed records.
INSERT INTO students (full_name, date_of_birth, admission_date, is_active)
SELECT v.full_name, v.date_of_birth::date, v.admission_date::date, TRUE
FROM (VALUES
    ('Ayaan Hossain', '2021-04-12', '2025-01-05'),
    ('Maliha Hossain','2022-02-20', '2025-01-05'),
    ('Rafi Ahmed',    '2021-09-08', '2025-01-05'),
    ('Zara Ahmed',    '2022-06-17', '2025-01-05')
) AS v(full_name, date_of_birth, admission_date)
WHERE NOT EXISTS (
    SELECT 1 FROM students s WHERE s.full_name = v.full_name
);

-- 4. Parent-student relationships.
-- parent1 has two children; parent2 and parent3 are connected to the Ahmed children.
INSERT INTO student_parent_relationships (student_id, parent_id, relationship_to_child)
SELECT s.id, p.id, v.relationship_to_child
FROM (VALUES
    ('Ayaan Hossain',  'parent1@preschool.test', 'Father'),
    ('Maliha Hossain', 'parent1@preschool.test', 'Father'),
    ('Rafi Ahmed',     'parent2@preschool.test', 'Mother'),
    ('Rafi Ahmed',     'parent3@preschool.test', 'Father'),
    ('Zara Ahmed',     'parent2@preschool.test', 'Mother'),
    ('Zara Ahmed',     'parent3@preschool.test', 'Father')
) AS v(student_name, parent_email, relationship_to_child)
JOIN students s ON s.full_name = v.student_name
JOIN student_parents p ON p.user_id = (
    SELECT u.id FROM users u WHERE u.email = v.parent_email
)
ON CONFLICT (student_id, parent_id) DO NOTHING;

-- 5. Academic sessions.
INSERT INTO academic_sessions (session_name, start_date, end_date, is_active)
VALUES
    ('2025-2026', DATE '2025-01-01', DATE '2025-12-31', FALSE),
    ('2026-2027', DATE '2026-01-01', DATE '2026-12-31', TRUE)
ON CONFLICT (session_name) DO NOTHING;

-- Ensure the intended active session is active and the older one is inactive.
UPDATE academic_sessions
SET is_active = CASE
    WHEN session_name = '2026-2027' THEN TRUE
    WHEN session_name = '2025-2026' THEN FALSE
    ELSE is_active
END
WHERE session_name IN ('2025-2026', '2026-2027');

-- 6. Enroll each sample student in both sample sessions.
INSERT INTO student_enrollments
    (student_id, academic_session_id, enrollment_date, end_date, status)
SELECT s.id, a.id,
       CASE WHEN a.session_name = '2025-2026' THEN DATE '2025-01-05'
            ELSE DATE '2026-01-01' END,
       CASE WHEN a.session_name = '2025-2026' THEN DATE '2025-12-31'
            ELSE NULL END,
       CASE WHEN a.session_name = '2025-2026' THEN 'completed'
            ELSE 'active' END
FROM students s
CROSS JOIN academic_sessions a
WHERE s.full_name IN ('Ayaan Hossain', 'Maliha Hossain', 'Rafi Ahmed', 'Zara Ahmed')
  AND a.session_name IN ('2025-2026', '2026-2027')
ON CONFLICT (student_id, academic_session_id) DO NOTHING;

COMMIT;

-- 7. Verification: expected row counts and account/profile associations.
SELECT 'users' AS table_name, COUNT(*) AS row_count FROM users
UNION ALL SELECT 'student_parents', COUNT(*) FROM student_parents
UNION ALL SELECT 'teachers', COUNT(*) FROM teachers
UNION ALL SELECT 'authorities', COUNT(*) FROM authorities
UNION ALL SELECT 'students', COUNT(*) FROM students
UNION ALL SELECT 'student_parent_relationships', COUNT(*) FROM student_parent_relationships
UNION ALL SELECT 'academic_sessions', COUNT(*) FROM academic_sessions
UNION ALL SELECT 'student_enrollments', COUNT(*) FROM student_enrollments
ORDER BY table_name;

SELECT u.email,
       CASE
           WHEN a.id IS NOT NULL THEN 'authority/admin'
           WHEN t.id IS NOT NULL THEN 'teacher'
           WHEN p.id IS NOT NULL THEN 'parent'
           ELSE 'no profile'
       END AS account_type,
       u.is_active
FROM users u
LEFT JOIN authorities a ON a.user_id = u.id
LEFT JOIN teachers t ON t.user_id = u.id
LEFT JOIN student_parents p ON p.user_id = u.id
WHERE u.email LIKE '%@preschool.test'
ORDER BY account_type, u.email;

-- Password verification (true means this SQL password matches the stored hash).
SELECT email,
       password_hash = crypt(
           CASE
               WHEN email = 'admin@preschool.test' THEN 'Admin@123'
               WHEN email LIKE 'teacher%@preschool.test' THEN 'Teacher@123'
               WHEN email LIKE 'parent%@preschool.test' THEN 'Parent@123'
           END,
           password_hash
       ) AS test_password_matches
FROM users
WHERE email IN (
    'admin@preschool.test',
    'teacher1@preschool.test', 'teacher2@preschool.test',
    'parent1@preschool.test', 'parent2@preschool.test', 'parent3@preschool.test'
)
ORDER BY email;


SELECT 'users' AS table_name, COUNT(*) AS total FROM users
UNION ALL
SELECT 'student_parents', COUNT(*) FROM student_parents
UNION ALL
SELECT 'teachers', COUNT(*) FROM teachers
UNION ALL
SELECT 'authorities', COUNT(*) FROM authorities
UNION ALL
SELECT 'students', COUNT(*) FROM students
UNION ALL
SELECT 'student_parent_relationships', COUNT(*) FROM student_parent_relationships
UNION ALL
SELECT 'academic_sessions', COUNT(*) FROM academic_sessions
UNION ALL
SELECT 'student_enrollments', COUNT(*) FROM student_enrollments
ORDER BY table_name;

SELECT
    u.id,
    u.email,
    u.is_active,
    a.full_name,
    a.designation
FROM users u
LEFT JOIN authorities a ON a.user_id = u.id
WHERE u.email = 'admin@preschool.test';

SELECT
    s.full_name AS student,
    a.session_name,
    e.enrollment_date,
    e.end_date,
    e.status
FROM student_enrollments e
JOIN students s ON s.id = e.student_id
JOIN academic_sessions a ON a.id = e.academic_session_id
ORDER BY s.full_name, a.start_date;