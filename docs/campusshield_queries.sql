-- =====================================================================
-- CAMPUSSHIELD - POSTGRESQL DATABASE SCHEMA & PRODUCTION QUERIES
-- University of Hyderabad (UoH) - SCIS
-- Course: MCA Major Project
-- Authors: Rishabh Omar (25MCMC27) & Lokesh Baraskar (25MCMC38)
-- Supervisor: Dr. Naveen Nekuri Sir
-- =====================================================================

-- =====================================================================
-- SECTION 1: DATABASE SCHEMA DEFINITION (DDL - DATA DEFINITION LANGUAGE)
-- =====================================================================

-- 1. Roles Table
CREATE TABLE IF NOT EXISTS roles (
    id SERIAL PRIMARY KEY,
    name VARCHAR(30) UNIQUE NOT NULL,
    description VARCHAR(150)
);

-- 2. Users Table (Core Authentication)
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(120) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role_id INTEGER NOT NULL REFERENCES roles(id) ON DELETE RESTRICT,
    is_active BOOLEAN DEFAULT TRUE,
    approval_status VARCHAR(20) DEFAULT 'APPROVED',
    rejection_reason TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login TIMESTAMP
);

-- 3. Departments Table
CREATE TABLE IF NOT EXISTS departments (
    id SERIAL PRIMARY KEY,
    code VARCHAR(20) UNIQUE NOT NULL,
    name VARCHAR(120) NOT NULL,
    building_location VARCHAR(120)
);

-- 4. Hostels Table
CREATE TABLE IF NOT EXISTS hostels (
    id SERIAL PRIMARY KEY,
    name VARCHAR(80) UNIQUE NOT NULL,
    capacity INTEGER,
    warden_contact VARCHAR(50)
);

-- 5. Gates Table (UoH Official 24x7 Gates)
CREATE TABLE IF NOT EXISTS gates (
    id SERIAL PRIMARY KEY,
    gate_number VARCHAR(20) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL,
    location_description VARCHAR(200),
    is_active BOOLEAN DEFAULT TRUE
);

-- 6. Students Profile Table
CREATE TABLE IF NOT EXISTS students (
    id SERIAL PRIMARY KEY,
    user_id INTEGER UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    college_id_number VARCHAR(30) UNIQUE NOT NULL,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    department_id INTEGER REFERENCES departments(id) ON DELETE RESTRICT,
    degree_program VARCHAR(80) NOT NULL,
    batch_year INTEGER NOT NULL,
    hostel_id INTEGER REFERENCES hostels(id) ON DELETE SET NULL,
    room_number VARCHAR(20),
    phone VARCHAR(20) NOT NULL,
    photo_url VARCHAR(255) NOT NULL,
    id_card_proof_url VARCHAR(255),
    is_inside_campus BOOLEAN DEFAULT TRUE
);

-- 7. Visitors Table (Master Directory)
CREATE TABLE IF NOT EXISTS visitors (
    id SERIAL PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    phone VARCHAR(20) NOT NULL,
    address VARCHAR(200),
    govt_id_type VARCHAR(30),
    govt_id_number VARCHAR(50),
    photo_url VARCHAR(255),
    vehicle_number VARCHAR(30)
);

-- 8. Pre-Registrations Table (Host Pass Generation)
CREATE TABLE IF NOT EXISTS pre_registrations (
    id SERIAL PRIMARY KEY,
    reference_code VARCHAR(30) UNIQUE NOT NULL,
    created_by_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    visitor_name VARCHAR(100) NOT NULL,
    visitor_phone VARCHAR(20) NOT NULL,
    category_id INTEGER REFERENCES visitor_categories(id),
    relationship VARCHAR(50),
    purpose TEXT NOT NULL,
    visit_date DATE NOT NULL,
    status VARCHAR(20) DEFAULT 'PRE_REGISTERED',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 9. Access Logs Table (Live Gate Transactions)
CREATE TABLE IF NOT EXISTS access_logs (
    id SERIAL PRIMARY KEY,
    access_id_code VARCHAR(30) UNIQUE NOT NULL,
    person_type VARCHAR(20) NOT NULL,
    visitor_id INTEGER REFERENCES visitors(id) ON DELETE SET NULL,
    pre_registration_id INTEGER REFERENCES pre_registrations(id) ON DELETE SET NULL,
    host_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    gate_id INTEGER NOT NULL REFERENCES gates(id),
    exit_gate_id INTEGER REFERENCES gates(id),
    guard_id INTEGER REFERENCES security_guards(id),
    exit_guard_id INTEGER REFERENCES security_guards(id),
    entry_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    exit_time TIMESTAMP,
    duration_minutes INTEGER,
    status VARCHAR(20) DEFAULT 'INSIDE' NOT NULL,
    verification_method VARCHAR(30)
);

-- 10. Blacklisted Visitors Table (Security Gating)
CREATE TABLE IF NOT EXISTS blacklisted_visitors (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    phone VARCHAR(20),
    govt_id_number VARCHAR(50),
    reason TEXT NOT NULL,
    added_by_user_id INTEGER NOT NULL REFERENCES users(id),
    status VARCHAR(20) DEFAULT 'ACTIVE',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for Fast Query Performance
CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
CREATE INDEX IF NOT EXISTS idx_students_college_id ON students(college_id_number);
CREATE INDEX IF NOT EXISTS idx_accesslogs_status ON access_logs(status, entry_time);
CREATE INDEX IF NOT EXISTS idx_prereg_ref ON pre_registrations(reference_code);


-- =====================================================================
-- SECTION 2: PRODUCTION BUSINESS SQL QUERIES (DML - DATA MANIPULATION)
-- =====================================================================

-- QUERY 1: Active Visitors Currently Inside Campus (Multi-Table Relational JOIN)
-- Used by Security Guards to monitor ongoing visitors inside campus
SELECT 
    al.access_id_code AS pass_code,
    al.person_type,
    v.full_name AS visitor_name,
    v.phone AS visitor_phone,
    g.name AS entry_gate,
    al.entry_time,
    u.username AS host_college_id
FROM access_logs al
LEFT JOIN visitors v ON al.visitor_id = v.id
LEFT JOIN gates g ON al.gate_id = g.id
LEFT JOIN users u ON al.host_user_id = u.id
WHERE al.status = 'INSIDE'
ORDER BY al.entry_time DESC;


-- QUERY 2: Security Blacklist Verification (Compound SQL OR Filter)
-- Runs at gate check-in to intercept prohibited individuals
SELECT id, name, phone, govt_id_number, reason 
FROM blacklisted_visitors 
WHERE status = 'ACTIVE' 
  AND (phone = '9876543210' 
       OR govt_id_number = 'AADH-1234-5678' 
       OR LOWER(name) LIKE '%ramesh%');


-- QUERY 3: Gate Traffic Statistics & Average Dwell Time (GROUP BY Aggregation)
-- Displays gate-by-gate analytics on Admin Dashboard
SELECT 
    g.name AS gate_name,
    COUNT(al.id) AS total_entries,
    COALESCE(ROUND(AVG(al.duration_minutes), 2), 0) AS avg_dwell_minutes,
    COUNT(CASE WHEN al.status = 'INSIDE' THEN 1 END) AS currently_inside
FROM gates g
LEFT JOIN access_logs al ON g.id = al.gate_id
GROUP BY g.id, g.name;


-- QUERY 4: Member Identity Verification (Zero-Log Look-up)
-- Displays student details to guard without inserting access logs
SELECT 
    s.college_id_number,
    s.first_name || ' ' || s.last_name AS full_name,
    d.name AS department,
    s.degree_program,
    h.name AS hostel,
    s.room_number,
    u.approval_status
FROM students s
JOIN users u ON s.user_id = u.id
JOIN departments d ON s.department_id = d.id
LEFT JOIN hostels h ON s.hostel_id = h.id
WHERE s.college_id_number = '25MCMC27' 
  AND u.is_active = TRUE;


-- QUERY 5: QR Pass Verification at Gate
-- Validates pre-registration code brought by visitor
SELECT 
    pr.reference_code,
    pr.visitor_name,
    pr.visitor_phone,
    pr.visit_date,
    pr.purpose,
    pr.status,
    u.username AS host_college_id
FROM pre_registrations pr
JOIN users u ON pr.created_by_user_id = u.id
WHERE pr.reference_code = 'PR-782190'
  AND pr.status = 'PRE_REGISTERED';


-- QUERY 6: Recording Visitor Exit (Dwell Duration & Exit Timestamp)
-- Updates record when visitor departs through gate
UPDATE access_logs
SET status = 'EXITED',
    exit_time = CURRENT_TIMESTAMP,
    exit_gate_id = 2,
    exit_guard_id = 1,
    duration_minutes = EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - entry_time)) / 60
WHERE id = 5 
  AND status = 'INSIDE';


-- QUERY 7: Historical Data Archival Migration
-- Moves old completed logs to archive table
INSERT INTO visitor_archive (access_id_code, person_type, entry_time, exit_time, duration_minutes, archived_at)
SELECT access_id_code, person_type, entry_time, exit_time, duration_minutes, CURRENT_TIMESTAMP
FROM access_logs
WHERE status = 'EXITED' 
  AND exit_time < (CURRENT_TIMESTAMP - INTERVAL '30 days');

DELETE FROM access_logs
WHERE status = 'EXITED' 
  AND exit_time < (CURRENT_TIMESTAMP - INTERVAL '30 days');
