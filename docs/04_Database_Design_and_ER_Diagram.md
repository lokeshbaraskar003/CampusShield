# Database Design & ER Diagram
## CampusShield - Smart Campus Visitor & Entry Portal

**Course:** Master of Computer Applications (MCA) Major Project  
**Department:** School of Computer and Information Sciences (SCIS)  
**Organisation:** University of Hyderabad  
**Authors:** Rishabh Omar (25MCMC27) & Lokesh Baraskar (25MCMC38)  
**Project Guide & Supervisor:** Dr. Naveen Nekuri Sir  
**Document Version:** 2.0 (Post-Execution & Verified)  
**Date:** November 2026  

---

## 1. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    ROLES ||--o{ USERS : assigns
    USERS ||--o| STUDENTS : profile
    USERS ||--o| FACULTY : profile
    USERS ||--o| SECURITY_GUARDS : profile
    DEPARTMENTS ||--o{ STUDENTS : enrolled_in
    DEPARTMENTS ||--o{ FACULTY : belongs_to
    HOSTELS ||--o{ STUDENTS : resides_in
    GATES ||--o{ ACCESS_LOGS : recorded_at
    SECURITY_GUARDS ||--o{ ACCESS_LOGS : logged_by
    USERS ||--o{ PRE_REGISTRATIONS : creates
    VISITOR_CATEGORIES ||--o{ PRE_REGISTRATIONS : classifies
    VISITOR_CATEGORIES ||--o{ ACCESS_LOGS : classifies
    VISITORS ||--o{ ACCESS_LOGS : enters
    PRE_REGISTRATIONS ||--o| ACCESS_LOGS : converts_to
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ AUDIT_LOGS : generates
    USERS ||--o{ BLACKLISTED_VISITORS : flags

    USERS {
        int id PK
        string username UK
        string email UK
        string password_hash
        int role_id FK
        boolean is_active
        string approval_status
        datetime created_at
    }

    STUDENTS {
        int id PK
        int user_id FK
        string college_id_number UK
        string first_name
        string last_name
        int department_id FK
        string degree_program
        int batch_year
        int hostel_id FK
        string room_number
        string phone
        string photo_url
        boolean is_inside_campus
    }

    FACULTY {
        int id PK
        int user_id FK
        string employee_id UK
        string first_name
        string last_name
        int department_id FK
        string designation
        string office_location
        string phone
        string photo_url
        boolean is_inside_campus
    }

    SECURITY_GUARDS {
        int id PK
        int user_id FK
        string badge_number UK
        string first_name
        string last_name
        int assigned_gate_id FK
        string shift
        string phone
        string photo_url
        string id_card_proof_url
    }

    VISITORS {
        int id PK
        string full_name
        string phone
        string address
        string govt_id_type
        string govt_id_number
        string photo_url
        string vehicle_number
    }

    PRE_REGISTRATIONS {
        int id PK
        string reference_code UK
        int created_by_user_id FK
        string visitor_name
        string visitor_phone
        string govt_id_type
        string govt_id_number
        string vehicle_number
        int category_id FK
        string relationship
        string purpose
        date visit_date
        string status
        datetime created_at
    }

    ACCESS_LOGS {
        int id PK
        string access_id_code UK
        string person_type
        int student_id FK
        int faculty_id FK
        int visitor_id FK
        int pre_registration_id FK
        int host_user_id FK
        int gate_id FK
        int exit_gate_id FK
        int guard_id FK
        int exit_guard_id FK
        datetime entry_time
        datetime exit_time
        int duration_minutes
        string status
        string verification_method
    }
```

---

## 2. Exhaustive Relational Schema Data Dictionary

### Table 1: `roles` (System User Roles)
| Field | Data Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTO_INCREMENT | Unique Role ID |
| `name` | VARCHAR(30) | UNIQUE, NOT NULL | Role Name (`ADMIN`, `GUARD`, `STUDENT`, `FACULTY`) |
| `description` | VARCHAR(150) | NULLABLE | Detailed Role Description |

### Table 2: `users` (Core Authentication Credentials)
| Field | Data Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTO_INCREMENT | System User ID |
| `username` | VARCHAR(50) | UNIQUE, NOT NULL, INDEX | College ID / Staff ID / Username |
| `email` | VARCHAR(120) | UNIQUE, NOT NULL, INDEX | User Email Address |
| `password_hash` | VARCHAR(255) | NOT NULL | Werkzeug/Bcrypt Salted Password Hash |
| `role_id` | INTEGER | FOREIGN KEY (`roles.id`), NOT NULL | Assigned Role Foreign Key |
| `is_active` | BOOLEAN | DEFAULT TRUE | Active Account Indicator |
| `approval_status`| VARCHAR(20) | DEFAULT 'APPROVED' | Status (`PENDING`, `APPROVED`, `REJECTED`) |
| `created_at` | DATETIME | DEFAULT UTC NOW | User Account Creation Time |

### Table 3: `departments` (Academic Departments & Schools)
| Field | Data Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTO_INCREMENT | Department ID |
| `code` | VARCHAR(20) | UNIQUE, NOT NULL | Department Code (e.g. `SCIS`, `PHYS`, `CHEM`) |
| `name` | VARCHAR(120) | NOT NULL | Full School / Department Name |
| `building_location`| VARCHAR(120)| NULLABLE | Building / Complex Location |

### Table 4: `hostels` (Campus Residential Hostels)
| Field | Data Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTO_INCREMENT | Hostel ID |
| `name` | VARCHAR(80) | UNIQUE, NOT NULL | Hostel Name (e.g. `MHK Hostel`, `LH-1`) |
| `capacity` | INTEGER | NULLABLE | Total Student Capacity |
| `warden_contact` | VARCHAR(50) | NULLABLE | Warden Mobile Number |

### Table 5: `gates` (Campus Physical Security Gates)
| Field | Data Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTO_INCREMENT | Gate ID |
| `gate_number` | VARCHAR(20) | UNIQUE, NOT NULL | Gate Identifier (`Gate 1`, `South Gate`, `North Gate`) |
| `name` | VARCHAR(100) | NOT NULL | Official Gate Designation Name |
| `location_description`| VARCHAR(200)| NULLABLE | Physical Location Description |
| `is_active` | BOOLEAN | DEFAULT TRUE | Gate Operational Status |

### Table 6: `students` (Student Profiles)
| Field | Data Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTO_INCREMENT | Student Record ID |
| `user_id` | INTEGER | FOREIGN KEY (`users.id`), NOT NULL | Associated User Account ID |
| `college_id_number`| VARCHAR(30) | UNIQUE, NOT NULL, INDEX | Official College ID (e.g. `25MCMC27`) |
| `first_name` | VARCHAR(50) | NOT NULL | First Name |
| `last_name` | VARCHAR(50) | NOT NULL | Last Name |
| `department_id` | INTEGER | FOREIGN KEY (`departments.id`) | Academic Department ID |
| `degree_program` | VARCHAR(80) | NOT NULL | Degree Program (e.g. MCA, M.Tech) |
| `batch_year` | INTEGER | NOT NULL | Enrollment Batch Year |
| `hostel_id` | INTEGER | FOREIGN KEY (`hostels.id`), NULLABLE | Residing Hostel ID |
| `room_number` | VARCHAR(20) | NULLABLE | Room Number |
| `phone` | VARCHAR(20) | NOT NULL | Contact Mobile Number |
| `photo_url` | VARCHAR(255) | NOT NULL | High-resolution Profile Photograph Location |
| `is_inside_campus`| BOOLEAN | DEFAULT TRUE | Campus Presence Indicator |

### Table 7: `faculty` (Faculty & Staff Profiles)
| Field | Data Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTO_INCREMENT | Faculty Record ID |
| `user_id` | INTEGER | FOREIGN KEY (`users.id`), NOT NULL | User Account ID |
| `employee_id` | VARCHAR(30) | UNIQUE, NOT NULL, INDEX | Staff Employee ID (e.g. `UOH-FAC-101`) |
| `first_name` | VARCHAR(50) | NOT NULL | First Name |
| `last_name` | VARCHAR(50) | NOT NULL | Last Name |
| `department_id` | INTEGER | FOREIGN KEY (`departments.id`) | Department ID |
| `designation` | VARCHAR(80) | NOT NULL | Academic Designation |
| `office_location` | VARCHAR(120)| NULLABLE | Office / Cabin Location |
| `phone` | VARCHAR(20) | NOT NULL | Contact Mobile Phone |
| `photo_url` | VARCHAR(255) | NOT NULL | Official Photograph Path |

### Table 8: `security_guards` (Security Guard Profiles)
| Field | Data Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTO_INCREMENT | Security Guard Record ID |
| `user_id` | INTEGER | FOREIGN KEY (`users.id`), NOT NULL | User Account ID |
| `badge_number` | VARCHAR(30) | UNIQUE, NOT NULL | Official Security Badge Number |
| `first_name` | VARCHAR(50) | NOT NULL | First Name |
| `last_name` | VARCHAR(50) | NOT NULL | Last Name |
| `assigned_gate_id`| INTEGER | FOREIGN KEY (`gates.id`) | Assigned Gate ID |
| `shift` | VARCHAR(20) | DEFAULT 'MORNING' | Duty Shift (`MORNING`, `EVENING`, `NIGHT`) |
| `phone` | VARCHAR(20) | NOT NULL | Duty Contact Phone |
| `photo_url` | VARCHAR(255) | NOT NULL | Guard Photograph Path |
| `id_card_proof_url`| VARCHAR(255) | NULLABLE | Uploaded Guard ID Card / Proof Document Path |

### Table 9: `visitor_categories` (Visitor Classification)
| Field | Data Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTO_INCREMENT | Category ID |
| `name` | VARCHAR(50) | NOT NULL | Category Name (Parent, Delivery, Worker) |
| `type_group` | VARCHAR(30) | NOT NULL | Group (`STUDENT_GUEST`, `FACULTY_GUEST`, `SERVICE`, `WORKER`) |
| `description` | VARCHAR(150) | NULLABLE | Category Description |

### Table 10: `visitors` (Visitor Master Records)
| Field | Data Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTO_INCREMENT | Visitor ID |
| `full_name` | VARCHAR(100) | NOT NULL | Visitor Full Name |
| `phone` | VARCHAR(20) | NOT NULL, INDEX | Mobile Phone Number |
| `address` | VARCHAR(200) | NULLABLE | Residential Address |
| `govt_id_type` | VARCHAR(30) | NULLABLE | ID Type (Aadhaar, PAN, DL, Voter ID) |
| `govt_id_number` | VARCHAR(50) | NULLABLE, INDEX | ID Number |
| `photo_url` | VARCHAR(255) | NULLABLE | WebRTC Webcam Photo Location |
| `vehicle_number` | VARCHAR(30) | NULLABLE | Vehicle Registration Number |

### Table 11: `pre_registrations` (Host Guest Pre-Registrations)
| Field | Data Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTO_INCREMENT | Pre-Registration ID |
| `reference_code` | VARCHAR(30) | UNIQUE, NOT NULL, INDEX | Pass Reference Code (`PR-XXXXXX`) |
| `created_by_user_id`| INTEGER| FOREIGN KEY (`users.id`), NOT NULL | Host User ID |
| `visitor_name` | VARCHAR(100) | NOT NULL | Visitor Full Name |
| `visitor_phone` | VARCHAR(20) | NOT NULL, INDEX | Visitor Phone Number |
| `category_id` | INTEGER | FOREIGN KEY (`visitor_categories.id`) | Category ID |
| `relationship` | VARCHAR(50) | NULLABLE | Relationship to Host |
| `purpose` | TEXT | NOT NULL | Purpose of Visit |
| `visit_date` | DATE | NOT NULL, INDEX | Scheduled Visit Date |
| `status` | VARCHAR(20) | DEFAULT 'PRE_REGISTERED', INDEX | Pass Status (`PRE_REGISTERED`, `APPROVED`, `CHECKED_IN`) |

### Table 12: `access_logs` (Live Gate Transaction Logs)
| Field | Data Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTO_INCREMENT | Access Transaction Log ID |
| `access_id_code`| VARCHAR(30) | UNIQUE, NOT NULL, INDEX | Access Code (`LOG-XXXXXX`) |
| `person_type` | VARCHAR(20) | NOT NULL | Person Category (`VISITOR`, `DELIVERY`, `WORKER`) |
| `visitor_id` | INTEGER | FOREIGN KEY (`visitors.id`), NULLABLE | Visitor ID |
| `pre_registration_id`| INTEGER| FOREIGN KEY (`pre_registrations.id`), NULLABLE | Pre-Registration Pass ID |
| `host_user_id` | INTEGER | FOREIGN KEY (`users.id`), NULLABLE | Host User ID |
| `gate_id` | INTEGER | FOREIGN KEY (`gates.id`), NOT NULL | Entry Gate ID |
| `exit_gate_id` | INTEGER | FOREIGN KEY (`gates.id`), NULLABLE | Exit Gate ID |
| `guard_id` | INTEGER | FOREIGN KEY (`security_guards.id`) | Entry Guard ID |
| `exit_guard_id` | INTEGER | FOREIGN KEY (`security_guards.id`) | Exit Guard ID |
| `entry_time` | DATETIME | DEFAULT UTC NOW, NOT NULL, INDEX | Server Entry Timestamp |
| `exit_time` | DATETIME | NULLABLE, INDEX | Server Exit Timestamp |
| `duration_minutes`| INTEGER | NULLABLE | Computed Visit Duration |
| `status` | VARCHAR(20) | DEFAULT 'INSIDE', NOT NULL, INDEX | Status (`INSIDE`, `EXITED`, `DENIED`) |

### Table 13: `blacklisted_visitors` (Security Restrictions)
| Field | Data Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTO_INCREMENT | Blacklist ID |
| `name` | VARCHAR(100) | NOT NULL | Individual Full Name |
| `phone` | VARCHAR(20) | NULLABLE, INDEX | Restricted Phone Number |
| `govt_id_number`| VARCHAR(50) | NULLABLE, INDEX | Restricted Govt ID Number |
| `reason` | TEXT | NOT NULL | Reason for Blacklisting |
| `added_by_user_id`| INTEGER| FOREIGN KEY (`users.id`), NOT NULL | Admin User ID |
| `status` | VARCHAR(20) | DEFAULT 'ACTIVE' | Status (`ACTIVE`, `INACTIVE`) |

### Table 14: `visitor_archive` (Historical Archive Table)
| Field | Data Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTO_INCREMENT | Archive Log ID |
| `access_id_code`| VARCHAR(30) | NOT NULL | Original Access Code |
| `person_type` | VARCHAR(20) | NOT NULL | Person Type |
| `entry_time` | DATETIME | NOT NULL | Historical Entry Timestamp |
| `exit_time` | DATETIME | NOT NULL | Historical Exit Timestamp |
| `duration_minutes`| INTEGER | NOT NULL | Total Visit Duration |
| `archived_at` | DATETIME | DEFAULT UTC NOW | Archival Migration Timestamp |

---

## 3. Database Indexing & Optimization Strategy

To guarantee query performance under **1.5 seconds**, the following B-Tree indexes are created:
1. `idx_users_username`: `users(username)`
2. `idx_students_college_id`: `students(college_id_number)`
3. `idx_faculty_employee_id`: `faculty(employee_id)`
4. `idx_prereg_ref`: `pre_registrations(reference_code)`
5. `idx_prereg_duplicate_check`: `pre_registrations(created_by_user_id, visitor_phone, visit_date)`

---

## 4. File Storage & Upload Asset Directories

CampusShield manages binary image and document storage on the host filesystem under `app/static/uploads/`, with persistent database string paths stored in relational tables:

```text
app/static/uploads/
├── photos/             # Profile & webcam capture photos (Students, Faculty, Guards, Walk-in Visitors)
├── id_cards/           # Official ID card proof documents & scans (Students, Faculty, Security Guards)
└── qr_codes/           # Dynamic PNG QR gate passes generated for pre-registered visitors
```

- **MIME Validation:** Strict file type validation on uploads (`.png`, `.jpg`, `.jpeg`, `.webp`, `.pdf`).
- **Path Sanitization:** Filenames sanitized using `werkzeug.utils.secure_filename` with random timestamp prefixes to eliminate directory traversal risks and collision.
6. `idx_accesslogs_status`: `access_logs(status, entry_time)`
7. `idx_blacklist_search`: `blacklisted_visitors(phone, govt_id_number)`
