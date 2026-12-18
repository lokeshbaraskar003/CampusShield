# MASTER ARCHITECTURAL, CODEBASE & OPERATIONAL PROMPT: CAMPUSSHIELD

You are an expert Systems Architect, Full-Stack Python/Flask Engineer, UI/UX Specialist, and Technical Documentation Expert.

This document is the **complete, authoritative, up-to-date technical and operational blueprint** for the **CampusShield — Smart Campus Visitor & Entry Portal** (Master of Computer Applications [MCA] Major Project, **University of Hyderabad [UoH]**).
**Authors:** Rishabh Omar (25MCMC27) & Lokesh Baraskar (25MCMC38)  
**Project Guide & Supervisor:** Dr. Naveen Nekuri Sir, School of Computer and Information Sciences (SCIS)  
**Document Version:** 2.0 (Post-Execution & Verified)  
**Date:** November 2026

Read this entire specification before making any code changes, UI edits, database migrations, or documentation updates. Every business rule, route, model field, validation constraint, UI invariant, and test expectation documented below reflects the **actual running codebase** and must be strictly preserved unless the user explicitly asks to change it.

---

## 1. PROJECT OVERVIEW & PROBLEM STATEMENT

### Real-World Institutional Problem
Traditional paper gate registers at large residential universities like the University of Hyderabad suffer from:
1. **Privacy Leakage:** Open logbooks expose phone numbers, hostel room numbers, addresses, and personal details to anyone standing at the gate.
2. **Gate Bottlenecks:** Manual entry takes 3–5 minutes per visitor/vehicle during peak hours.
3. **Zero Blacklist Enforcement:** Guards cannot reliably cross-check paper entries against banned or restricted individuals.
4. **No Real-Time Occupancy Visibility:** Security administrators cannot see who is currently inside campus, who invited them, or how long they stayed.

### The CampusShield Solution
CampusShield is a full-stack Flask web portal that:
- Performs instant **Student, Faculty, and Security Guard identity verification** with full profile details and visual photo comparison — **without logging routine member movements** (Zero-Log Privacy Mandate).
- Enables self-service **Visitor/Guest Pre-Registration** with optional Valid ID and Vehicle Number, dynamically generated **QR Code Gate Passes (`PR-XXXXXX`)**, dual-layer duplicate prevention, pre-verification editing, and **permanent locking after guard verification**.
- Supports **QR Pass Scanning (`html5-qrcode`)** and **Walk-In Gate Registration** enforcing **WebRTC live camera capture only** (compulsory person photo + optional vehicle & extra photos; storage file uploads blocked).
- Runs **real-time Blacklist screening** against phone number, government ID, and name.
- Tracks live campus occupancy across strictly **two 24x7 campus gates (`South Gate` and `North Gate`)**, auto-calculates visit duration upon exit, lets hosts inspect full guard-filled walk-in details & live photos by clicking any visitor history row, exports filtered CSV reports, maintains immutable audit trails, and archives old `EXITED` records while strictly exempting `INSIDE` occupants.

---

## 2. TECHNOLOGY STACK & RUNTIME ENVIRONMENT

- **Language & Backend:** Python 3.10+, Flask 3.x (Application Factory pattern in `app/__init__.py`) with 7 Blueprints (`auth`, `student`, `faculty`, `guard`, `admin`, `reports`, `api`).
- **ORM & Database:** Flask-SQLAlchemy (SQLite 3 zero-config local fallback at `instance/campusshield.db`; PostgreSQL 14+ in production via `DATABASE_URL`).
  - Automatic SQLite column upgrades run at startup via `ensure_sqlite_schema_updates()` in `run.py`.
  - Automatic two-gate enforcement runs at startup via `ensure_uoh_two_gates()` in `run.py`.
- **Auth & Security:** Flask-Login (session auth), Werkzeug salted password hashing (`generate_password_hash` / `check_password_hash`), Flask-WTF / WTForms, Flask-Mail (gracefully simulates email printing in testing/local environments without SMTP).
- **QR & Imaging:** `qrcode>=7.4.2`, `Pillow>=10.0.0`.
- **Frontend:** HTML5, Jinja2 templates, Bootstrap 5.3.2 (CDN), FontAwesome 6.4.2 (CDN), Google Fonts (`Inter`), custom light high-contrast UoH CSS (`app/static/css/main.css`), Vanilla JS (`main.js`, `camera.js`, `guard_verify.js`), `html5-qrcode@2.3.8`.
- **Cache Control:** `SEND_FILE_MAX_AGE_DEFAULT = 0` in `config.py` so CSS/JS updates reflect immediately on browser refresh.
- **Dual HTTP + HTTPS LAN Mirror Architecture (Critical for Phone/Laptop Live Cameras):**
  - Primary server runs on `http://0.0.0.0:5000` (`run.py`).
  - Simultaneously, `start_https_mirror_server(app, port=5443)` generates/loads a self-signed TLS certificate (`instance/ssl/cert.pem`, `instance/ssl/key.pem` with local LAN IP SANs) and serves HTTPS on `0.0.0.0:5443`.
  - `@app.before_request` (`redirect_lan_http_to_https` in `app/__init__.py`) automatically redirects plain HTTP `GET`/`HEAD` requests from non-localhost LAN IPs to `https://<LAN_IP>:5443` so browsers on phones/other laptops allow WebRTC `navigator.mediaDevices.getUserMedia` camera access. Localhost (`127.0.0.1`, `localhost`, `::1`, `testclient`) remains plain HTTP.
  - For phones on the same Wi-Fi to connect on Windows, inbound TCP ports `5000` and `5443` must be allowed in Windows Firewall.

---

## 3. PROJECT DIRECTORY STRUCTURE

```text
CampusShield/
├── run.py                          # Entrypoint: db init, SQLite migration, auto-seed, 2-gate sync, HTTP :5000 + HTTPS :5443 mirror
├── config.py                       # Config class (SECRET_KEY, DATABASE_URL/SQLite fallback, Flask-Mail, uploads, max 16MB)
├── seed.py                         # Drops/recreates DB and seeds roles, departments, hostels, 2 gates, categories, users, blacklist, pre-reg, settings
├── requirements.txt                # Python dependencies
├── MASTER_PROMPT.md                # This master context document
├── README.md                       # Project README
├── .env.example                    # Environment template
├── instance/
│   ├── campusshield.db             # Local SQLite database (auto-created)
│   └── ssl/{cert.pem, key.pem}     # Auto-generated self-signed TLS cert for LAN HTTPS :5443
├── app/
│   ├── __init__.py                 # create_app(), extensions (db, login_manager, mail), LAN HTTP->HTTPS hook, blueprint registration, 404/500 handlers
│   ├── models/
│   │   ├── __init__.py             # Exports all 18 SQLAlchemy models
│   │   ├── user.py                 # Role, User (email_verified), Department, Hostel, Gate, EmailOTP
│   │   ├── member.py               # Student, Faculty, SecurityGuard
│   │   ├── visitor.py              # VisitorCategory, Visitor, PreRegistration (with get_qr_base64())
│   │   ├── log.py                  # AccessLog, BlacklistedVisitor, Notification, AuditLog, SystemSetting
│   │   └── archive.py              # VisitorArchive
│   ├── routes/
│   │   ├── __init__.py             # Exports all 7 Blueprints
│   │   ├── auth.py                 # /, /login, /register, /verify-registration-otp, /resend-registration-otp, /cancel-unverified-registration, /forgot-password, /reset-password, /resend-reset-otp, /logout, /profile
│   │   ├── student.py              # /student/dashboard, /pre-register, /edit-prereg/<id>, /delete-prereg/<id>
│   │   ├── faculty.py              # /faculty/dashboard, /pre-register, /edit-prereg/<id>, /delete-prereg/<id>
│   │   ├── guard.py                # /guard/dashboard, /verify-member, /verify-visitor, /register-visitor, /pre-registrations, /checkin-prereg/<id>, /active-inside, /record-exit/<id>, /entry-logs, /visitor-log/<id>
│   │   ├── admin.py                # /admin/dashboard, /users, /departments, /hostels, /gates, /blacklist, /audit-logs, /settings, /run-archival-now
│   │   ├── reports.py              # /reports/ (filtered table + CSV export)
│   │   └── api.py                  # /api/lookup-member/<college_id>, /api/check-blacklist, /api/live-stats
│   ├── services/
│   │   ├── __init__.py             # Re-exports service functions
│   │   ├── access_service.py       # Validation, expiry, locking, pre-reg update/delete, blacklist, member lookup, visitor entry/exit
│   │   ├── archive_service.py      # Retention setting & EXITED-only cold archival engine
│   │   ├── audit_service.py        # Immutable AuditLog writer
│   │   ├── notification_service.py # In-app Notification + email/simulated SMTP dispatcher
│   │   └── otp_service.py          # Secure 6-digit Email OTP generation, hashing, 10-min expiry, 5-attempt limit & SMTP/dev delivery
│   ├── static/
│   │   ├── css/main.css            # UoH light high-contrast design system, dashboard pill tabs, clickable rows, .relationship-badge
│   │   ├── js/
│   │   │   ├── main.js             # Auto-dismiss alerts, live clock, password toggle, digits-only phone, auto-uppercase IDs
│   │   │   ├── camera.js           # WebRTC live camera capture for person, vehicle, and multi-extra walk-in photos (remove/recapture)
│   │   │   └── guard_verify.js     # html5-qrcode scanner & member/visitor verification UI helpers
│   │   └── uploads/{photos,id_cards,visitors}/
│   └── templates/
│       ├── base.html               # Master layout, role-aware navbar, flash alerts, UoH footer (South Gate & North Gate 24x7)
│       ├── partials/notifications_drawer.html  # Right-side Bootstrap Offcanvas drawer for Gate Arrival Alerts
│       ├── auth/{login.html, register.html, verify_otp.html, forgot_password.html, reset_password.html, profile.html}
│       ├── student/{dashboard.html, pre_register.html, edit_prereg.html}
│       ├── faculty/{dashboard.html, pre_register.html, edit_prereg.html}
│       ├── guard/{dashboard.html, verify_member.html, verify_visitor.html, register_visitor.html, pre_registrations.html, active_inside.html, entry_logs.html, visitor_detail.html, _entry_attribution.html, _status_filter_bar.html, _visitor_detail_body.html, _visitor_list_table.html}
│       ├── admin/{dashboard.html, users.html, departments.html, hostels.html, gates.html, blacklist.html, audit_logs.html, settings.html}
│       ├── reports/index.html
│       └── errors/{404.html, 500.html}
├── tests/
│   └── test_workflows.py           # Comprehensive 31-test end-to-end unittest suite (100% OK in ~83s)
└── docs/                           # SRS, Feasibility, Architecture, ER Diagram, Use Cases, DFDs, Flowcharts, Test Plan, Deployment, User Guide, Testing Doc
```

---

## 4. COMPLETE DATABASE SCHEMA (16 RELATIONAL TABLES)

1. **`roles`**: `id`, `name` (`ADMIN`, `GUARD`, `STUDENT`, `FACULTY`), `description`.
2. **`users`**: `id`, `username` (unique, indexed — College ID / Employee ID / Guard username / `admin`), `email` (unique, indexed), `password_hash`, `role_id` (FK), `is_active` (bool), `approval_status` (`PENDING`, `APPROVED`, `REJECTED`), `rejection_reason` (Text), `created_at`, `last_login`. Helper property: `role_name`.
3. **`departments`**: `id`, `code` (unique, e.g. `SCIS`), `name`, `building_location`.
4. **`hostels`**: `id`, `name` (unique, e.g. `MHK Hostel`), `capacity`, `warden_contact`.
5. **`gates`**: `id`, `gate_number` (unique), `name`, `location_description`, `is_active`. *(UoH operational policy enforces strictly 2 active 24x7 gates: `South Gate` and `North Gate`.)*
6. **`students`**: `id`, `user_id` (unique FK), `college_id_number` (unique, indexed), `first_name`, `last_name`, `department_id` (FK), `degree_program`, `batch_year`, `hostel_id` (nullable FK), `room_number`, `phone` (indexed), `photo_url`, `id_card_proof_url`, `is_inside_campus`. Property: `full_name`.
7. **`faculty`**: `id`, `user_id` (unique FK), `employee_id` (unique, indexed), `first_name`, `last_name`, `department_id` (FK), `designation`, `office_location`, `phone`, `photo_url`, `id_card_proof_url`, `is_inside_campus`. Property: `full_name`.
8. **`security_guards`**: `id`, `user_id` (unique FK), `badge_number` (unique), `first_name`, `last_name`, `assigned_gate_id` (FK), `phone`, `photo_url`, `id_card_proof_url`. Property: `full_name`.
9. **`visitor_categories`**: `id`, `name` (unique — 11 seeded categories), `type_group` (`VISITOR`, `DELIVERY`, `WORKER`), `description`.
10. **`visitors`**: `id`, `full_name`, `phone` (indexed), `address`, `govt_id_type`, `govt_id_number` (indexed), `photo_url`, `vehicle_number`, `vehicle_photo_url`, `extra_photos` (JSON array string), `created_at`. Property: `extra_photo_list` (safely parses JSON to list).
11. **`pre_registrations`**: `id`, `reference_code` (unique, indexed, `PR-XXXXXX`), `created_by_user_id` (FK `users.id`), `visitor_name`, `visitor_phone`, `govt_id_type` (optional), `govt_id_number` (optional), `vehicle_number` (optional), `photo_url`, `category_id` (FK), `relationship` (optional), `purpose`, `visit_date` (Date), `expected_arrival` (Time), `expected_departure` (Time), `destination_info`, `status` (`PRE_REGISTERED`, `APPROVED`, `VERIFIED`, `CHECKED_IN`, `INSIDE`, `EXITED`, `REJECTED`, `EXPIRED`, `CANCELLED`), `created_at`. Method: `get_qr_base64()` generates base64 PNG QR containing `CAMPUSSHIELD:QR:{reference_code}`.
12. **`access_logs`**: `id`, `access_id_code` (unique, indexed, `LOG-XXXXXX`), `person_type` (`STUDENT`, `FACULTY`, `VISITOR`, `DELIVERY`, `WORKER`), `student_id`, `faculty_id`, `visitor_id`, `pre_registration_id`, `host_user_id`, `gate_id`, `exit_gate_id`, `guard_id`, `exit_guard_id`, `entry_time`, `exit_time`, `duration_minutes`, `status` (`INSIDE`, `EXITED`, `DENIED`, `BLACKLISTED`), `verification_method` (`MANUAL_GUARD`, `PRE_REG_CODE`, `COLLEGE_ID_LOOKUP`, `QR_SCAN`), `notes`.
    - Properties: `is_pre_registered`, `resolved_host_user`, `host_display` (`{name, id, role}`), `person_display_name`. Method: `calculate_duration()`.
13. **`blacklisted_visitors`**: `id`, `name`, `phone` (indexed), `govt_id_number` (indexed), `reason`, `added_by_user_id`, `created_at`, `status` (`ACTIVE`, `INACTIVE`).
14. **`visitor_archive`**: `id`, `original_access_id`, `access_id_code`, `person_type`, `person_name`, `contact_phone`, `college_id_or_emp_id`, `host_name`, `entry_gate_name`, `exit_gate_name`, `entry_time`, `exit_time`, `duration_minutes`, `verification_method`, `archived_at`.
15. **`notifications`**: `id`, `recipient_user_id`, `title`, `message`, `type` (`INFO`, `ARRIVAL`, `SECURITY`, `PRE_REG`, `ACCOUNT_APPROVAL`), `is_read`, `created_at`.
16. **`audit_logs`**: `id`, `user_id`, `action`, `ip_address`, `details`, `timestamp` (indexed).
17. **`system_settings`**: `id`, `key` (unique, e.g. `retention_period_days`), `value`, `description`.

*(Note: 17 tables total across the 5 model modules.)*

---

## 5. COMPLETE ROUTE & API ENDPOINT MAP (36 ROUTES)

### Auth Blueprint (`app/routes/auth.py`)
| Methods | Path | Endpoint | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | `auth.index` | Redirects authenticated users to role dashboard; renders login otherwise |
| `GET, POST` | `/login` | `auth.login` | Authenticates user; blocks `PENDING`, `REJECTED` (shows reason), or inactive accounts |
| `GET, POST` | `/register` | `auth.register` | Public Student/Faculty self-registration -> creates `EMAIL_UNVERIFIED` draft (`is_active=False`), emails 6-digit OTP, redirects to `/verify-registration-otp` |
| `GET, POST` | `/verify-registration-otp` | `auth.verify_registration_otp` | Verifies 6-digit Email OTP -> marks `email_verified=True` and forwards registration to Admin as `PENDING` |
| `POST` | `/resend-registration-otp` | `auth.resend_registration_otp` | Invalidates previous OTP and sends a fresh 6-digit registration OTP (30s cooldown) |
| `POST` | `/cancel-unverified-registration` | `auth.cancel_unverified_registration` | Deletes an abandoned `EMAIL_UNVERIFIED` registration draft so user can fix email/details and re-register |
| `GET, POST` | `/forgot-password` | `auth.forgot_password` | Accepts College/Employee ID or Email for active approved accounts; emails 6-digit Password Reset OTP |
| `GET, POST` | `/reset-password` | `auth.reset_password` | Verifies 6-digit reset OTP + new password confirmation; updates password hash, invalidates OTP, logs security audit & notification |
| `POST` | `/resend-reset-otp` | `auth.resend_reset_otp` | Resends fresh 6-digit Password Reset OTP (30s cooldown) |
| `GET` | `/logout` | `auth.logout` | Logs audit event and ends session |
| `GET, POST` | `/profile` | `auth.profile` | View/update own profile photo (upload or URL) and phone (10 digits, no duplicates) |

### Student Blueprint (`app/routes/student.py`, `@student_required`)
| Methods | Path | Endpoint | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/student/dashboard` | `student.dashboard` | Simplified 2-tab dashboard (`Pre-Registered Visitors & QR Codes` + `Permitted Visitor History`), notifications drawer, QR & guard-details modals |
| `GET, POST` | `/student/pre-register` | `student.pre_register` | Create pre-registration pass with optional Valid ID & Vehicle Number |
| `GET, POST` | `/student/edit-prereg/<int:pre_id>` | `student.edit_prereg` | Edit own unverified pre-registration; blocked once guard verifies/checks in |
| `POST` | `/student/delete-prereg/<int:pre_id>` | `student.delete_prereg` | Delete own unvisited/unapproved pre-registration |

### Faculty Blueprint (`app/routes/faculty.py`, `@faculty_required`)
| Methods | Path | Endpoint | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/faculty/dashboard` | `faculty.dashboard` | Simplified 2-tab dashboard (`Pre-Registered Guests & QR Passes` + `Faculty Visitor History`), notifications drawer, QR & guard-details modals |
| `GET, POST` | `/faculty/pre-register` | `faculty.pre_register` | Create official guest pre-registration pass |
| `GET, POST` | `/faculty/edit-prereg/<int:pre_id>` | `faculty.edit_prereg` | Edit own unverified guest pre-registration; blocked once verified |
| `POST` | `/faculty/delete-prereg/<int:pre_id>` | `faculty.delete_prereg` | Delete own unvisited/unapproved guest pre-registration |

### Guard Blueprint (`app/routes/guard.py`, `@guard_required` allows `GUARD` & `ADMIN` with restrictions)
| Methods | Path | Endpoint | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/guard/dashboard` | `guard.dashboard` | Minimal shared guard dashboard (redirects `ADMIN` to `/admin/dashboard`) |
| `GET, POST` | `/guard/verify-member` | `guard.verify_member` | Check Student/Faculty/Guard ID -> displays full profile details & Active/Inactive banner; **NO `AccessLog` saved** |
| `GET, POST` | `/guard/verify-visitor` | `guard.verify_visitor` | QR scan (`CAMPUSSHIELD:QR:` stripped) or manual lookup + automatic blacklist screening |
| `GET, POST` | `/guard/register-visitor` | `guard.register_visitor` | Walk-in registration: **live camera capture only** (compulsory person photo, optional vehicle & extra photos), optional active Host ID validation |
| `GET` | `/guard/pre-registrations` | `guard.pre_registrations` | Search/list active pre-registrations (displays `"Person not added or none"` if Valid ID omitted) |
| `POST` | `/guard/checkin-prereg/<int:pre_id>` | `guard.checkin_prereg` | Check in pre-registered visitor, mark pass `CHECKED_IN` (permanently locking host edits), notify host |
| `GET` | `/guard/active-inside` | `guard.active_inside` | Shared live occupancy view with All / Still Inside / Exited filter bar |
| `POST` | `/guard/record-exit/<int:log_id>` | `guard.process_exit` | **`GUARD`-only** (blocks `ADMIN`); records exit gate, exit guard, timestamp, and `duration_minutes` |
| `GET` | `/guard/entry-logs` | `guard.entry_logs` | Shared entry/exit logbook across all guards (read-only for `ADMIN`) |
| `GET` | `/guard/visitor-log/<int:log_id>` | `guard.visitor_log_detail` | Full visitor, photos, host, pre-reg, entry & exit details (returns `_visitor_detail_body.html` for AJAX `?partial=1` or full page) |

### Admin & Reports Blueprints (`app/routes/admin.py`, `app/routes/reports.py`, `@admin_required`)
| Methods | Path | Endpoint | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/admin/dashboard` | `admin.dashboard` | KPI stats, pending users, active occupants, recent logs, recent audit events |
| `GET, POST` | `/admin/users` | `admin.users` | Approve/Reject (with reason & re-evaluation), toggle active, change role, create `GUARD` accounts, search by College/Employee/Badge ID, username, email, or name |
| `GET, POST` | `/admin/departments` | `admin.departments` | View/add departments (duplicate code protected) |
| `GET, POST` | `/admin/hostels` | `admin.hostels` | View/add hostels (positive capacity & duplicate name protected) |
| `GET, POST` | `/admin/gates` | `admin.gates` | View/add/toggle active status of gates |
| `GET, POST` | `/admin/blacklist` | `admin.blacklist` | Add, deactivate (`remove`), and reactivate blacklisted visitors |
| `GET` | `/admin/audit-logs` | `admin.audit_logs` | Read-only immutable security audit trail (latest 200) |
| `GET, POST` | `/admin/settings` | `admin.settings` | Configure `retention_period_days` (strictly integer `7` to `365`) |
| `POST` | `/admin/run-archival-now` | `admin.archive_now` | Manually triggers `run_archival()` |
| `GET` | `/reports/` | `reports.index` | Multi-filter access log report (`person_type`, `gate_id`, `status`) + `?export=csv` download (`CampusShield_Report.csv`) |

### Internal JSON API Blueprint (`app/routes/api.py`, `@login_required`)
| Methods | Path | Endpoint | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/lookup-member/<college_id>` | `api.lookup_member` | JSON profile & active status lookup for Student/Faculty/Guard |
| `GET` | `/api/check-blacklist` | `api.api_check_blacklist` | Real-time JSON blacklist check (`?phone=&govt_id=&name=`) |
| `GET` | `/api/live-stats` | `api.live_stats` | JSON count of currently `INSIDE` occupants |

---

## 6. CRITICAL BUSINESS RULES & SECURITY INVARIANTS

Any AI modifying CampusShield **MUST NEVER VIOLATE** these core rules:

1. **Zero-Log Privacy Mandate (Member Gate Checks):**
   - `check_member_status()` (`/guard/verify-member`) checks Student, Faculty, and Security Guard status and renders full profile details + Active/Inactive banner.
   - It **MUST NEVER** insert a row into `access_logs`.
2. **Strict Phone & ID Validation:**
   - All phone numbers (user registration, profile update, pre-registration, walk-in visitor) must be **strictly 10 ASCII digits** (`re.fullmatch(r'[0-9]{10}', phone)` — no spaces, hyphens, `+91`, or special characters).
   - User registration & profile updates reject duplicate phone numbers across `Student`, `Faculty`, and `SecurityGuard` (`validate_user_phone`).
   - Student College ID must match `^\d{2}[A-Z]{4}\d{2}$` (e.g., `25MCMC27`) and Student email must end with `@uohyd.ac.in`.
   - Government IDs, Host IDs, and Vehicle Numbers are auto-uppercased both client-side (`.auto-uppercase-id`) and server-side.
3. **Pre-Registration Lifecycle, Optional ID/Vehicle, Editing & Post-Verification Lock:**
   - `visit_date` cannot be earlier than today (`parse_valid_visit_date`).
   - `expire_past_pre_registrations()` runs automatically on dashboard/pre-reg/verify views and sets past-date `PRE_REGISTERED`/`APPROVED` passes to `CANCELLED` with a host notification.
   - Duplicate active pre-registrations for the same `(created_by_user_id, visitor_phone, visit_date)` are blocked.
   - **Valid ID is optional** on pre-registration: if omitted, `govt_id_type` and `govt_id_number` are stored as `None`, and both host pass modal and guard views display **`Person not added or none`**.
   - **Vehicle Number is optional**: stored uppercase when visitor has a vehicle; otherwise `None` and displayed as **`No Vehicle (Pedestrian / Walking)`**.
   - **Edit Before Verification / Lock After Guard Check-In:**
     - `is_prereg_locked(pre)` returns `True` if `pre.status in ('CHECKED_IN', 'INSIDE', 'EXITED', 'VERIFIED', 'CANCELLED', 'EXPIRED', 'REJECTED')` OR any `AccessLog` references `pre.id`.
     - Before verification: host can edit via `/student/edit-prereg/<id>` or `/faculty/edit-prereg/<id>` and delete via `/delete-prereg/<id>`.
     - After guard check-in: all edit/delete attempts are rejected server-side, and UI displays `Locked (Verified)` in the table and `Locked — Verified by Guard` in the pass modal.
4. **Live Camera Only for Walk-In Registration (No Storage Uploads):**
   - `/guard/register-visitor` rejects any request containing uploaded files in `request.files` (`_has_uploaded_storage_files()`).
   - **Person Current Photo (`photo_url` base64 from WebRTC)** is strictly compulsory.
   - Optional live Vehicle Photo (`vehicle_photo_data`) and unlimited Extra Photos (`extra_photo_data` list) are saved as files under `app/static/uploads/visitors/`.
   - Optional `host_college_id` must match an **active and approved** CampusShield member (`resolve_active_host_member`); invalid or inactive Host IDs cancel registration.
5. **Host Visibility of Walk-In Visitor Details:**
   - In Student & Faculty dashboards, the **Permitted Visitor History** tab lists both Pre-Registered and Walk-In entries linked to that host.
   - Clicking any row opens `#visitorLogModal{{ log.id }}` / `#visitorLogModalFac{{ log.id }}`, displaying all guard-filled details: live camera photos (person, vehicle, extra), phone, valid ID proof, vehicle info, address, purpose, entry/exit gates, guard name & badge number, verification method, and visit duration.
6. **Guard & Admin Role Separation:**
   - All guards share unified visibility of all visitor entry/exit records across gates.
   - Guard dashboard table stays minimal (Name, Entry Gate, Exit Gate, Status); clicking any row reveals full details.
   - Admin viewing `/guard/dashboard` is redirected to `/admin/dashboard`. Admin views `/guard/entry-logs`, `/guard/active-inside`, and `/guard/visitor-log/<id>` **read-only**; only `GUARD` can POST to `/guard/record-exit/<id>`.
   - UoH strictly maintains **two 24x7 gates**: `South Gate` and `North Gate`.
7. **Archival Safety Exemption:**
   - `run_archival()` migrates `AccessLog` rows where `status == 'EXITED'` and `exit_time <= cutoff_date` into `visitor_archive`, and **strictly skips `status == 'INSIDE'`** regardless of age.

---

## 7. UI/UX DESIGN SYSTEM & IMPORTANT FRONTEND INVARIANTS

- **Theme:** Clean, high-contrast **light institutional theme** (UoH Navy `--uoh-navy`, UoH Gold `--uoh-gold`, crisp white cards on soft slate background). Avoid dark `bg-dark` overlays on member/visitor verification cards.
- **Simplified Host Dashboard Layout (`student/dashboard.html` & `faculty/dashboard.html`):**
  - Top profile summary card with **one single prominent CTA button** (`Pre-Register New Visitor` / `Pre-Register Official Guest`) and an `Alerts` bell button opening the right-side `#notificationsDrawer` offcanvas.
  - Below it: **one unified full-width card** with **two clean segmented pill tabs** (`.dashboard-nav-pills`):
    1. `My Pre-Registered Visitors & QR Codes` (Faculty: `Pre-Registered Guests & QR Passes`)
    2. `Permitted Visitor History` (Faculty: `Faculty Visitor History`) with `Click row to see guard details` hint badge.
  - Do **not** add redundant duplicate Pre-Register buttons inside the card or a side-by-side split toggle.
- **High-Contrast Modal Badges:**
  - Never combine Bootstrap `.badge.bg-primary` with `.text-primary` (renders solid blue text on solid blue background).
  - Always use the dedicated `.relationship-badge` (and `.relationship-badge.empty-rel`) CSS classes in `app/static/css/main.css` for the Relationship field in `#qrModal` / `#qrModalFac`.
- **Template Text Compatibility with Automated Tests:**
  - Keep raw `&` (not `&amp;`) in button text like `Check Details & Pass` and `SAVE & UPDATE PRE-REGISTRATION`, as unit tests assert exact HTML substring matches.
  - Keep both Bootstrap `tab-pane` elements rendered in the DOM simultaneously so server-side HTML tests can inspect both Pre-Registrations and Visitor History.

---

## 8. SEEDED EVALUATION CREDENTIALS (`seed.py`)

| Role | Username / ID | Password | Status & Profile |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin` | `Admin@123` | Active (`admin@uohyd.ac.in`) |
| **Security Guard** | `guard1` | `Guard@123` | Active, Ramesh Kumar, Badge `UOH-SG-001`, assigned to `North Gate` |
| **Student 1** | `25MCMC27` | `Student@123` | Active, Aarav Sharma, SCIS, MCA 2025, MHK Hostel Room 302 |
| **Student 2** | `25MCMC38` | `Student@123` | Active, Rohan Patel, SCIS, MCA 2025, MHK Hostel Room 305 |
| **Pending Student** | `25MCMC99` | `Student@123` | `PENDING` / Inactive, Vikram Singh (for testing Admin approval) |
| **Faculty** | `UOH-FAC-101` | `Faculty@123` | Active, Dr. K.V. Rao, Professor, SCIS, Room 204 |

- **Seeded Blacklist Entry:** `Suresh Verma` | Phone: `9998887776` | Govt ID: `1234-5678-9012`.
- **Seeded Pre-Registration:** `PR-849201` (Visitor `Sunil Sharma`, host `25MCMC27`, Brother, Vehicle `TS09AB1234`).

---

## 9. RUNNING, SEEDING & TESTING COMMANDS

All commands run from the project root (`CampusShield/`) using the project virtual environment:

```powershell
# 1. Start the development server (HTTP :5000 + LAN HTTPS mirror :5443)
.\venv\Scripts\python.exe run.py

# 2. Reset and re-seed the SQLite database with fresh evaluation data
.\venv\Scripts\python.exe seed.py

# 3. Run the complete 24-test automated verification suite (MUST pass 100% after any change)
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

### Automated Test Suite Coverage (`tests/test_workflows.py` — 24 Tests)
1. `test_student_registration_validation_rules` — Student ID regex, `@uohyd.ac.in` email, 10-digit phone.
2. `test_admin_rejection_storage_and_reevaluation` — Rejection reason storage and admin re-approval.
3. `test_student_and_faculty_gate_check_no_logs` — Zero-Log privacy policy on member ID checks.
4. `test_full_profile_registration_and_admin_details` — Full profile capture & admin review.
5. `test_prereg_past_date_rejection_and_auto_cancellation` — Past date rejection & automatic expiry.
6. `test_registration_phone_strict_digits_and_no_duplicates` — Strict 10 digits & cross-profile uniqueness.
7. `test_user_delete_pre_registration` — Host deletion of unvisited passes & protection of checked-in/others' passes.
8. `test_visitor_phone_compulsory_and_strict_digits` — Compulsory strict 10-digit visitor phone.
9. `test_guard_verify_member_light_contrast` — Light high-contrast verification UI (no `bg-dark` overlays).
10. `test_notifications_drawer_right_bell_icon` — Offcanvas right-side alerts drawer & bell trigger.
11. `test_guard_walkin_live_camera_only_multi_photo` — Rejects file uploads; enforces live camera person + vehicle + extra photos.
12. `test_lan_http_redirects_to_https_mirror_for_camera` — LAN HTTP->HTTPS `:5443` redirect while localhost stays HTTP.
13. `test_guard_walkin_host_id_validation_and_uppercase_ids` — Host ID active-user validation & auto-uppercasing.
14. `test_guard_shared_entry_exit_records_across_guards` — Shared guard visibility, attribution, exit gate/guard tracking.
15. `test_uoh_only_two_24x7_gates_south_and_north` — Strictly South Gate & North Gate 24x7 enforcement.
16. `test_entry_logs_display_host_for_prereg_and_walkin_with_host` — Host & guard attribution in entry logs.
17. `test_guard_dashboard_minimal_and_visitor_row_detail_view` — Minimal guard table + clickable row AJAX detail modal.
18. `test_admin_portal_dashboard_audit_toggles_and_master_data` — Admin KPIs, master data, user/gate/blacklist toggles, settings validation.
19. `test_admin_visitor_records_read_only_and_dashboard_redirect` — Admin read-only guard views & dashboard redirect.
20. `test_admin_search_user_by_college_id` — Admin user search by College/Employee/Badge ID across roles.
21. `test_guard_verify_member_shows_full_user_details` — Comprehensive user profile display when guard checks any ID.
22. `test_preregistration_valid_id_optional_and_guard_view_person_not_added_or_none` — Optional Valid ID & `"Person not added or none"` display.
23. `test_preregistration_edit_allowed_before_verification_and_locked_after_entry` — Pre-verification editing & post-verification permanent lock.
24. `test_walkin_visitor_guard_filled_details_viewable_by_host_user_on_dashboard_row_click` — Host clicking history row sees all guard-recorded details & live photos.
25. `test_registration_email_otp_required_before_admin_forwarding` — Enforces 6-digit Email OTP before forwarding registration to Admin (`EMAIL_UNVERIFIED` hidden from Admin, resend, cancel).
26. `test_forgot_password_email_otp_and_reset_flow` — Password reset via Email OTP (ID/email lookup, wrong/expired OTP rejection, single-use invalidation, new password login).

---

## 10. INSTRUCTIONS FOR THE RECEIVING AI

You now hold the complete, exact architectural and operational specification of **CampusShield**.
1. **When writing or modifying code:**
   - Preserve all 7 business invariants in Section 6 and all UI invariants in Section 7.
   - Keep Student and Faculty portals symmetrical whenever changing pre-registration, dashboard, or modal features.
   - Always run `.\venv\Scripts\python.exe -m unittest discover -s tests -v` after edits and add new unit tests for any new feature or bug fix.
2. **When generating documentation or UML diagrams:**
   - Use institutional branding: **Master of Computer Applications (MCA) Project, University of Hyderabad**.
   - Accurately depict the zero-log member verification policy, two 24x7 gates (South Gate & North Gate), live-camera-only walk-in capture, optional ID/vehicle pre-registration with post-verification lock, host row-click guard detail inspection, blacklist interception, and EXITED-only archival safety exemption.
   - In UML Use Case diagrams, use proper `<<include>>` (e.g., Verify Member includes Visual Photo Check; Pre-Register includes Duplicate Validation & QR Generation; Check-in includes Blacklist Screening; Exit includes Duration Calculation) and `<<extend>>` (e.g., Vehicle/Extra Live Snapshots extend Walk-in Registration; Blacklist Alert extends Blacklist Screening; Edit Pre-Registration extends Pre-Registration when unlocked).
3. Acknowledge that you have ingested this full project context and are ready to assist.
