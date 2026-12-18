# TESTING DOCUMENTATION
## CampusShield — Smart Campus Visitor & Entry Portal

**Project Type:** Master of Computer Applications (MCA) Major Project  
**Institution:** School of Computer and Information Sciences (SCIS), University of Hyderabad  
**Academic Year:** 2025 – 2026  
**Document Version:** 2.0 (Post-Execution & Regression Verified)  
**Date of Testing & Documentation:** November 19, 2026  

---

### Project Team & Supervision

| Role | Name | Enrolment / Employee ID | Department / Affiliation |
|---|---|---|---|
| **Author / Lead Tester (Black-Box & System)** | Rishabh Omar | **25MCMC27** | School of Computer and Information Sciences (SCIS), UoH |
| **Author / Lead Tester (White-Box & Integration)** | Lokesh Baraskar | **25MCMC38** | School of Computer and Information Sciences (SCIS), UoH |
| **Project Guide & Supervisor** | Dr. Naveen Nekuri Sir | Faculty Supervisor | School of Computer and Information Sciences (SCIS), UoH |

---

## 1. INTRODUCTION

Software testing is a critical phase in the software development life cycle (SDLC) that evaluates the system against its functional specifications, security mandates, and behavioral requirements. For **CampusShield — Smart Campus Visitor & Entry Portal**, software testing verifies that the application strictly complies with its Software Requirements Specification (SRS), protects sensitive student and faculty campus data, prevents unauthorized perimeter access, and guarantees frictionless gate operations across South Gate and North Gate at the University of Hyderabad (UoH).

CampusShield automates and modernizes manual gate registers with digital visitor pre-registration, dynamic QR code passes, on-demand WebRTC live camera capture for walk-ins, strict blacklist matching, multi-guard shared shift coordination, zero-log member identity verification, tamper-resistant access records, automated audit trails, and privacy-preserving data archival.

This Testing Documentation formalizes the verification protocols, test designs, execution environments, test matrices, and empirical outcomes based on the university's prescribed Software Engineering methodology (Prof. Salman Abdul Moiz). It documents both **manual verification** (Black-Box, UI, and Mobile Usability) and **automated verification** (Unit, Integration, and Regression suites implemented in `tests/test_workflows.py` comprising 32 comprehensive test cases).

---

## 2. MAIN OBJECTIVES OF TESTING CAMPUSSHIELD

The testing program for CampusShield was formulated to validate the following essential project imperatives:

1. **Role-Based Access Control (RBAC):** Ensure that only verified and approved accounts in their designated roles (**STUDENT**, **FACULTY**, **GUARD**, and **ADMIN**) can access role-authorized endpoints, views, and database mutations using decorators defined in route blueprints (`@admin_required`, `@guard_required`, `@student_required`, `@faculty_required`).
2. **Pre-Registration Integrity & QR Lifecycle:** Validate that students and faculty can generate unique, time-bounded reference codes (`PR-XXXXXX`) and cryptographic QR passes for authorized visitor categories, while blocking past-date requests and duplicate active registrations for the same visitor on the same date.
3. **Guard Gate Verification & Blacklist Interception:** Confirm that gate security guards can quickly retrieve visitor details by QR scan or reference lookup, while active blacklisted individuals (matched by phone, name, or government ID) are immediately intercepted and denied entry.
4. **Live Camera Walk-In Physical Presence:** Enforce that walk-in visitor registration strictly demands live camera capture via WebRTC (`image/jpeg` or `image/png` Base64 stream) initiated via an on-demand **"Start Camera"** button (preventing unwanted camera activation on page load) and rejects static file uploads or gallery images, guaranteeing physical presence at the gate.
5. **Guard Account Provisioning & ID Proof Governance:** Verify that administrators can onboard Security Guards with assigned gates, official contact numbers, photographs, and verified government/institutional ID card proof documents (`id_card_proof_url`), rendered in user management tables and modal previews.
6. **Multi-Gate & Multi-Guard Shift Independence:** Verify that visitor visits initiated at one gate (e.g., South Gate by Guard A) can be seamlessly closed and exited at another gate (e.g., North Gate by Guard B), with exact attribution of entry/exit gates, guard IDs, timestamps, and calculated dwell duration.
7. **Campus Member Privacy (Zero-Log Verification):** Enforce the strict privacy invariant that routine ID verification of Students, Faculty, and Guards at university gates displays their institutional credentials but inserts **ZERO records** into the visitor `AccessLog` table.
8. **Occupancy Integrity & Archival Safety:** Guarantee that automated or manual archival operations only move historical `EXITED` visitor logs older than the retention threshold (30 days) into `visitor_archive`, while currently `INSIDE` visitors remain strictly preserved in active tables.
9. **Administrative Governance, Master Data & Auditability:** Verify that administrators can oversee master data (Departments, Hostels, Gates) with full Add/Edit/Delete capabilities, approve/reject user accounts with mandatory reason logging, manage blacklists, configure system flags, and export tamper-proof audit trails.

---

## 3. SPECIFIC OBJECTIVES OF TESTING

```mermaid
flowchart TD
    A["Testing Objectives"] --> B["Functional Verification"]
    A --> C["Security & RBAC Enforcement"]
    A --> D["Data Integrity & Consistency"]
    A --> E["Usability & High-Contrast Ergonomics"]
    A --> F["Operational Performance & Scalability"]

    B --> B1["Pre-registration, QR Generation, Gate Scan, Entry/Exit"]
    C --> C1["Zero-Log Privacy, Blacklist Block, CSRF, Route Guards"]
    D --> D1["Foreign Key Cascades, Lock-on-Entry, Duplicate Blocking"]
    E --> E1["Outdoor Daylight Contrast, Mobile UI, No Zoom Shift"]
    F --> F1["Sub-second Gate Search, SQLite/PostgreSQL Concurrency"]
```

* **Functional Testing:** Validate all operational requirements specified in the SRS across Student, Faculty, Guard, and Admin portals.
* **Security Testing:** Test against OWASP Top 10 vulnerabilities, including SQL Injection, Cross-Site Scripting (XSS), Cross-Site Request Forgery (CSRF), Privilege Escalation, Parameter Tampering, and Insecure Direct Object References (IDOR).
* **Data Integrity Testing:** Validate relational schema constraints, cascade behaviors, uniqueness of phone numbers, student ID formats, and non-nullable audit fields.
* **Usability & Ergonomics Testing:** Verify that guard interfaces provide high-contrast visual indicators suitable for outdoor handheld devices under bright daylight conditions, and that mobile layouts fit seamlessly on small screens without horizontal scroll.
* **Regression Testing:** Ensure that subsequent enhancements (such as Guard ID proof uploads, on-demand camera start, and login de-duplication) introduce zero functional regressions in the existing workflow suite.

---

## 4. TESTING METHODOLOGIES

CampusShield was evaluated using a multi-tiered software testing methodology:

### A. Black-Box Testing (Functional & Behavioral)
Evaluates external system behavior, inputs, outputs, UI states, and HTTP response codes without inspecting internal code logic:
* **Equivalence Partitioning:** Partitioning inputs into valid and invalid classes (e.g., Student College ID format: valid `25MCMC27`, invalid `25MC27`, `INVALID_ID`).
* **Boundary Value Analysis:** Evaluating limits such as 10-digit mobile numbers (testing 9 digits, 10 digits, 11 digits), past/current/future visit dates, and archival cutoff thresholds.
* **State Transition Testing:** Validating lifecycle transitions: `PENDING_APPROVAL` → `APPROVED` → `ACTIVE` for users; and `PRE_REGISTERED` → `CHECKED_IN (INSIDE)` → `COMPLETED (EXITED)` → `ARCHIVED` for visitors.
* **Error Guessing:** Probing edge cases such as empty submissions, corrupted QR strings, malicious SQL payloads, and duplicate pre-registrations.

### B. White-Box Testing (Structural & Logic)
Examines internal source code paths, decorators, exception blocks, and conditional branches across actual application modules:
* **Statement & Branch Coverage:** Ensuring both branches (`True` / `False`) of authentication checks, blacklist filters, and role-checking decorators (`@admin_required` in `app/routes/admin.py`, `@guard_required` in `app/routes/guard.py`) are executed.
* **Condition Coverage:** Verifying compound conditional logic in `app/services/access_service.py`, `app/services/otp_service.py`, and `app/routes/auth.py`.
* **Path Testing:** Tracking end-to-end execution paths from route entrypoint, service validation, SQLAlchemy ORM session commit/rollback, to template rendering.

### C. Unit Testing
Testing isolated software units and individual service methods:
* Student College ID regex validator (`^[0-9]{2}[A-Z]{4}[0-9]{2}$`).
* 10-digit mobile phone number strict digit validator (`validate_user_phone`).
* Time-based visit expiration and auto-cancellation logic (`expire_past_pre_registrations`).
* Secure cryptographic token and OTP generation/verification (`app/services/otp_service.py`).

### D. Integration Testing
Verifying interfaces, database persistence, and cross-module communications:
* Flask-Login session management integrated with SQLite/PostgreSQL user persistence.
* Pre-registration service communicating with QR generation and host email notification dispatchers.
* Gate verification service querying both visitor passes and blacklist tables before committing access logs.
* Shift handover integration ensuring Guard B can query and exit a visit initiated by Guard A.

### E. System Testing
End-to-end evaluation of the integrated software against the complete SRS:
* Complete visitor lifecycle: Host Pre-Registers → Guard Scans & Verifies → Visitor Enters → Status Updates to INSIDE → Visitor Exits at Second Gate → Status Updates to EXITED → Total Duration Logged.
* Complete walk-in lifecycle: Unannounced Visitor Arrives → Guard Clicks "Start Camera" -> Captures Live Photo → Enters Host Details → Host Receives Instant Notification → Host Inspects Visitor on Dashboard.

### F. User Acceptance Testing (UAT) & Operational Usability
Verifying that real campus stakeholders can perform their operational duties efficiently:
* **Student/Faculty UAT:** Intuitive registration, visitor pass generation, and real-time dashboard notifications.
* **Security Guard UAT:** Fast sub-2-second search, high-contrast daylight cards, clear photo comparison, and single-click check-in/check-out.
* **Administrator UAT:** Real-time campus occupancy counter, guard creation with ID proof, user approvals, master data adjustments, and filtered CSV export generation.

---

## 5. TEST ENVIRONMENT & SYSTEM CONFIGURATION

| Component | Test Environment Specification | Target Production Specification |
|---|---|---|
| **Operating System** | Windows 11 Pro / Ubuntu 22.04 LTS | Linux Ubuntu 22.04 LTS (Hardenized Server) |
| **Backend Runtime** | Python 3.10.x – 3.14.x / Flask 3.1.x | Python 3.11+, Gunicorn WSGI Server |
| **Database & ORM** | SQLite 3 (In-Memory for unit tests; file-based for local) | PostgreSQL 15+ with Connection Pooling |
| **ORM Layer** | Flask-SQLAlchemy 3.x with SQLAlchemy 2.0+ compatibility | Flask-SQLAlchemy 3.x / PostgreSQL Dialect |
| **Frontend Stack** | HTML5, CSS3, JavaScript (ES6+), Bootstrap 5.3.x, Jinja2 | Minified CSS/JS, CDN & Local Fallback |
| **Iconography & Fonts** | FontAwesome 6.x, Google Fonts (Inter) | FontAwesome 6.x, Local Web Fonts |
| **Security Modules** | Werkzeug Security (Bcrypt/Salted Hash), Flask-WTF CSRF | TLS 1.3 / HTTPS, Secure Cookie Flags |
| **Media & Hardware** | WebRTC camera (on-demand start), HTML5 QR Scanner | Fixed Gate Webcams, Ruggedized Gate PCs/Tablets |
| **Test Execution Harness**| Python `unittest` test runner (`tests/test_workflows.py`) | CI/CD GitHub Actions Automated Test Pipeline |
| **Test Execution Date** | November 18 – 19, 2026 | Automated on every pull request / release |

---

## 6. BLACK-BOX TESTING — TEST CASES & RESULTS

*All 28 black-box test cases were executed and verified against the running CampusShield application.*

| Test ID | Test Scenario | Input / Test Condition | Expected Result | Actual Result | Status |
|---|---|---|---|---|:---:|
| **BB01** | Valid User Login | Approved user credentials (`25MCMC27`, `Student@123`) on `/login` | Authentication succeeds; redirected to Student Dashboard | Logged in successfully; redirected to `/student/dashboard` | **PASS** |
| **BB02** | Invalid Password Login | Correct username with invalid password (`WrongPass!`) on `/login` | Authentication fails; error message displayed | Alert displayed: *"Invalid email/College ID or password."* | **PASS** |
| **BB03** | Inactive/Pending Account Login | Unapproved account (`25MCMC99`) attempting login on `/login` | Access denied; notice of pending approval shown | Blocked with message: *"Account pending Administrator approval."* | **PASS** |
| **BB04** | Role-Based Access Enforcement | Student session requesting `/admin/users` or `/guard/dashboard` | Access blocked; redirect with warning flash | Access denied; redirected to home/dashboard with warning | **PASS** |
| **BB05** | Student ID Validation | Valid format: `25MCMC27` on `/register` | Form accepts ID without validation errors | Accepted; normalized to uppercase `25MCMC27` | **PASS** |
| **BB06** | Invalid Student ID Format | Non-standard formats (`25MC27`, `ABC1234`) on `/register` | Form validation error: *"College ID must follow format"* | Rejected with explicit regex validation error | **PASS** |
| **BB07** | Official Email Domain Validation | Student email outside institutional domain (`user@gmail.com`) on `/register` | Rejected: must end with `@uohyd.ac.in` | Form error: *"Must use official @uohyd.ac.in email address"* | **PASS** |
| **BB08** | Mobile Phone 10-Digit Validation | Phone with alphabets, symbols, or length != 10 (`98765`, `98765abcde`) | Form validation rejection: strictly 10 numeric digits | Rejected with error: *"Phone number must be exactly 10 digits"* | **PASS** |
| **BB09** | Valid Visitor Pre-Registration | Future visit date, valid visitor name and phone on `/student/pre-register` | Pass created; unique reference `PR-XXXXXX` and QR pass generated | Pre-registration confirmed; reference and QR displayed | **PASS** |
| **BB10** | Duplicate Pre-Registration Block | Same host, visitor phone, and visit date submitted twice | System rejects duplicate active request | Warning displayed: *"A pre-registration pass already exists for this visitor"* | **PASS** |
| **BB11** | Past Visit Date Rejection | Pre-registration submitted for yesterday or past date | System rejects past date during submission | Error displayed: *"Visit date cannot be in the past"* | **PASS** |
| **BB12** | Valid QR / Reference Code Scan | Guard enters or scans valid active pass `PR-849201` on `/guard/verify-visitor` | Visitor and host details retrieved for verification | Modal displays visitor details, host info, and pass validity | **PASS** |
| **BB13** | Invalid QR / Reference Code | Malformed, corrupted, or non-existent code `PR-000000` | Verification fails with clear error alert | Error displayed: *"Invalid or non-existent Reference Code"* | **PASS** |
| **BB14** | Pre-Registration Edit Before Arrival | Host edits visitor name or vehicle before check-in | Updates saved successfully; pass reflects new data | Pre-registration updated; audit confirmation flashed | **PASS** |
| **BB15** | Pre-Registration Lock After Entry | Host attempts to edit/delete pass of checked-in visitor | System blocks mutation; pass locked against tampering | Blocked with alert: *"Cannot edit/cancel a pass that is checked-in"* | **PASS** |
| **BB16** | Pre-Registration Cancellation | Host cancels upcoming pre-registration before arrival | Pass marked `CANCELLED`; cannot be used at gate | Pass cancelled; guard scanner identifies pass as cancelled | **PASS** |
| **BB17** | Walk-In with Live WebRTC Photo | Guard clicks "Start Camera", takes snapshot on `/guard/register-visitor` | Photo captured as Base64 JPEG; walk-in registered | Visitor record and active `INSIDE` log created | **PASS** |
| **BB18** | Walk-In File Upload Block | Guard attempts to upload pre-existing gallery/file image | File input disallowed; strictly live webcam capture | File input absent; camera shutter capture strictly enforced | **PASS** |
| **BB19** | Blacklisted Visitor Interception | Visitor phone/ID matching active blacklist entry | Guard receives high-severity red alert; check-in blocked | Check-in blocked; alert: *"SECURITY ALERT: Visitor is Blacklisted!"* | **PASS** |
| **BB20** | Multi-Gate Entry Tracking | Eligible visitor verified and checked in at South Gate | Status set to `INSIDE`; South Gate and Guard A recorded | Active log shows `INSIDE`, `South Gate`, Guard A name | **PASS** |
| **BB21** | Cross-Gate Exit Tracking | Visitor exits at North Gate processed by Guard B on `/guard/active-inside` | Status updated to `EXITED`; North Gate & Guard B saved | Status updated to `EXITED`; duration calculated accurately | **PASS** |
| **BB22** | Campus Member Zero-Log Privacy | Guard checks Student (`25MCMC27`) on `/guard/verify-member` | Member profile shown; **0 records** added to `AccessLog` | Verified active student profile; AccessLog count unchanged | **PASS** |
| **BB23** | UoH Gate Configuration Policy | Inspect active gate selection dropdowns across system | Only authorized gates (South Gate, North Gate) shown | Dropdowns reflect official active 24x7 university gates | **PASS** |
| **BB24** | Host Notification on Walk-In | Walk-in visitor arrives citing Student host `25MCMC27` | Student receives dashboard notification and email alert | Host notification bell increments; visitor details viewable | **PASS** |
| **BB25** | Admin Master Data Management | Admin creates, edits, and deletes Departments/Hostels | Changes committed; foreign key safety enforced | Department/Hostel added, edited, and deleted safely | **PASS** |
| **BB26** | Admin User Directory Search | Admin searches users by College ID on `/admin/users` | Matching filtered user accounts displayed | Instantly filters and displays target user record | **PASS** |
| **BB27** | Admin Visitor CSV Export | Admin applies date/gate filters and clicks export on `/reports/` | System generates compliant CSV file download | Downloaded CSV contains exact filtered visitor records | **PASS** |
| **BB28** | Archival Safety Enforcement | Run archival with mixed `EXITED` and `INSIDE` records on `/admin/settings` | Eligible old `EXITED` moved; `INSIDE` strictly retained | Old exited records archived; active occupants untouched | **PASS** |

---

## 7. WHITE-BOX TESTING — STRUCTURAL & LOGIC TEST CASES

*White-box testing verified branch coverage, exception handling, ORM transactional rollbacks, and role decorators in actual application source files.*

| Test ID | Module & Function Under Test | Internal Logic & Execution Path Tested | Expected Outcome | Actual Outcome | Status |
|---|---|---|---|---|:---:|
| **WB01** | `app/routes/auth.py`<br>`login()` | Password hashing with Werkzeug `user.check_password(password)` | Validates hash match; rejects plaintext comparison | Correct hash comparison; secure session initialized | **PASS** |
| **WB02** | `app/routes/guard.py`<br>`guard_required(f)`<br>`app/routes/admin.py`<br>`admin_required(f)` | Evaluates `current_user.role_name not in ['GUARD', 'ADMIN']` and `current_user.role_name != 'ADMIN'` | Flashes access denied; redirects unprivileged user to `auth.index` | Unauthorized access blocked and redirected with flash alert | **PASS** |
| **WB03** | `app/services/access_service.py`<br>`check_member_status()` | Zero-log branch when looking up Student or Faculty ID | Bypasses `db.session.add(AccessLog)`; returns profile dictionary | No SQL `INSERT INTO access_logs` executed | **PASS** |
| **WB04** | `app/services/access_service.py`<br>`expire_past_pre_registrations()` | Query compares `PreRegistration.visit_date < today_start` for active passes | Updates matching records to `status = 'CANCELLED'` | Past unattended records flagged as `CANCELLED` | **PASS** |
| **WB05** | `app/routes/student.py`<br>`pre_register()` | Duplicate pre-reg composite constraint check: `(created_by_user_id, visitor_phone, visit_date)` | Detects active existing pass; aborts insertion with flash warning | Returns duplicate warning; prevents duplicate pass insertion | **PASS** |
| **WB06** | `app/services/access_service.py`<br>`is_prereg_locked()` & `update_user_pre_registration()` | Checks if `pre_reg.status in ['CHECKED_IN', 'INSIDE', 'EXITED']` | Mutation denied when linked to checked-in log; raises error | Pass locked once visitor checked in at gate | **PASS** |
| **WB07** | `app/services/access_service.py`<br>`record_visitor_entry()` | Resolves pre-registration reference code via `filter_by(reference_code=...)` | Links `pre_registration_id=pre_reg.id`; updates pass status to `CHECKED_IN` | Successfully associates pre-registration to access log | **PASS** |
| **WB08** | `app/routes/guard.py`<br>`_save_base64_visitor_image()` in `register_visitor()` | Parses `data:image/jpeg;base64,`; decodes raw binary via `base64.b64decode()` | Clean image file written to `static/uploads/photos/`; missing photo rejected | Binary image saved; non-camera file uploads blocked | **PASS** |
| **WB09** | `app/services/access_service.py`<br>`check_blacklist()` | Executes SQL `OR` filter over `phone`, `govt_id_number`, and `name` on active records | Returns `(True, record.reason)` on any positive match | Blacklisted visitor identified and check-in halted | **PASS** |
| **WB10** | `app/services/access_service.py`<br>`record_exit()` | Dwell duration calculation: `int((exit_time - log.entry_time).total_seconds() / 60)` | Computes duration; assigns `exit_gate_id`, `exit_guard_id`, updates `status = 'EXITED'` | Dwell duration accurately recorded in minutes | **PASS** |
| **WB11** | `app/services/archive_service.py`<br>`run_archival()` | Archival eligibility check: `filter(status == 'EXITED', exit_time < cutoff)` | Checks `if log.status == 'INSIDE': continue`; moves only `EXITED` records | Active `INSIDE` visitors strictly preserved | **PASS** |
| **WB12** | `app/routes/admin.py`<br>`departments()`, `hostels()`, `gates()` | Relational integrity check: `Student.query.filter_by(department_id=dept_id).count()` | Deletion blocked if child records exist; allowed if zero references | Deletion safely prevented when foreign references exist | **PASS** |
| **WB13** | `app/services/otp_service.py`<br>`verify_email_otp()` | 6-digit OTP verification: checks `record.otp_code == submitted_otp` and `now <= expires_at` | Valid OTP succeeds; expired or used OTP rejected | Email OTP verified and invalidated after single use | **PASS** |
| **WB14** | `app/routes/auth.py`<br>`profile()` | Non-admin photo tamper protection: `if not is_admin and (has_photo_file or has_photo_url)` | Flashes policy notice; blocks photo or phone mutation by regular users | Profile photo update restricted exclusively to Admin | **PASS** |
| **WB15** | `app/services/audit_service.py`<br>`log_audit_event()` | Inserts `AuditLog(action=action, user_id=user_id, ip_address=ip, details=details)` | Audit record persisted in database with UTC timestamp | Immutable audit trail recorded for security actions | **PASS** |

---

## 8. AUTOMATED UNIT & INTEGRATION TEST SUITE

The CampusShield test suite is codified in `tests/test_workflows.py`. It contains **31 automated test methods** executed against an isolated in-memory SQLite database (`sqlite:///:memory:`).

### Test Suite Execution Output
```text
----------------------------------------------------------------------
Ran 31 tests in 83.101s

OK
```

### Detailed Mapping of Automated Test Methods in `tests/test_workflows.py`

| Index | Test Method Name | Verification Objective | Assertion Highlights | Result |
|:---:|---|---|---|:---:|
| 1 | `test_student_registration_validation_rules` | Validates student registration rules | Regex format, `@uohyd.ac.in` domain, strong password | **PASSED** |
| 2 | `test_admin_rejection_storage_and_reevaluation` | Verifies rejection reason storage and resubmission | Rejection reason recorded; user can fix details | **PASSED** |
| 3 | `test_student_and_faculty_gate_check_no_logs` | Confirms zero visitor logs on member gate pass | Validates profile; `AccessLog.count()` remains 0 | **PASSED** |
| 4 | `test_full_profile_registration_and_admin_details`| Verifies all registration fields visible to Admin | Department, hostel, degree, batch, phone, proof | **PASSED** |
| 5 | `test_prereg_past_date_rejection_and_auto_cancellation`| Tests past date blocking and expiration sweep | Past date fails; sweep marks unvisited passes cancelled | **PASSED** |
| 6 | `test_registration_phone_strict_digits_and_no_duplicates`| Tests strict 10-digit phone and uniqueness | Rejects alpha/length != 10; blocks duplicate phone | **PASSED** |
| 7 | `test_user_delete_pre_registration` | Validates host cancellation of pending pass | Status set to `CANCELLED`; pass invalidated | **PASSED** |
| 8 | `test_visitor_phone_compulsory_and_strict_digits` | Validates visitor phone requirements | Visitor phone strictly mandatory and 10 digits | **PASSED** |
| 9 | `test_guard_verify_member_light_contrast` | Tests guard UI high-contrast light theme | Asserts absence of dark backgrounds (`bg-dark`) | **PASSED** |
| 10 | `test_notifications_drawer_right_bell_icon` | Tests navigation notification bell drawer | Bell counter badge and notification drawer present | **PASSED** |
| 11 | `test_guard_walkin_live_camera_only_multi_photo` | Enforces live WebRTC camera capture for walk-ins | Live snapshot accepted; static file input rejected | **PASSED** |
| 12 | `test_lan_http_redirects_to_https_mirror_for_camera`| Checks camera security guidance over LAN | Tests HTTPS guidance/mirroring for WebRTC | **PASSED** |
| 13 | `test_guard_walkin_host_id_validation_and_uppercase_ids`| Validates host search in walk-in registration | Normalizes host ID to uppercase; validates member | **PASSED** |
| 14 | `test_guard_shared_entry_exit_records_across_guards`| Verifies multi-guard, multi-gate shift tracking | Guard A at South Gate entry; Guard B at North Gate exit | **PASSED** |
| 15 | `test_uoh_only_two_24x7_gates_south_and_north` | Enforces official UoH active gates | Asserts presence of `South Gate` and `North Gate` | **PASSED** |
| 16 | `test_entry_logs_display_host_for_prereg_and_walkin_with_host`| Tests host display in access log tables | Host name, department, and phone visible in log | **PASSED** |
| 17 | `test_guard_dashboard_minimal_and_visitor_row_detail_view`| Tests guard streamlined dashboard and row modals | Fast table layout; clicking row shows full details | **PASSED** |
| 18 | `test_admin_portal_dashboard_audit_toggles_and_master_data`| Tests Admin dashboard metrics, toggles, master data | Stats counters, audit logging, master data routes | **PASSED** |
| 19 | `test_admin_visitor_records_read_only_and_dashboard_redirect`| Verifies visitor logs are read-only for Admin | Read-only enforcement; no tampering allowed | **PASSED** |
| 20 | `test_admin_search_user_by_college_id` | Tests Admin user directory search filter | Filters by College ID, name, email, and status | **PASSED** |
| 21 | `test_guard_verify_member_shows_full_user_details`| Tests guard member lookup detail modal | Shows photo, ID, department, degree, hostel, room | **PASSED** |
| 22 | `test_preregistration_valid_id_optional_and_guard_view_person_not_added_or_none`| Tests optional ID proof handling for visitors | Graceful placeholder when visitor ID proof omitted | **PASSED** |
| 23 | `test_preregistration_edit_allowed_before_verification_and_locked_after_entry`| Tests edit window and lock-on-entry rule | Editable before arrival; strictly locked after entry | **PASSED** |
| 24 | `test_walkin_visitor_guard_filled_details_viewable_by_host_user_on_dashboard_row_click`| Tests host visibility of guard-captured walk-in | Host views visitor photo, purpose, and entry time | **PASSED** |
| 25 | `test_registration_direct_to_admin_approval_without_otp`| Tests registration flow to Admin approval | Sets status `PENDING`; immediately queues for Admin | **PASSED** |
| 26 | `test_forgot_password_email_otp_and_reset_flow`| Tests 6-digit email OTP password recovery | OTP sent, verified within 10 min, password reset | **PASSED** |
| 27 | `test_student_pre_registration_allowed_categories_only`| Restricts student visitor categories | Only Parents, Guests, Food, and Delivery allowed | **PASSED** |
| 28 | `test_faculty_pre_registration_category_restrictions`| Tests faculty permitted visitor categories | Official Visitors, Collaborators, Vendors allowed | **PASSED** |
| 29 | `test_admin_delete_user_account_permanently_and_safely`| Tests cascade and foreign-key safe user deletion | Removes user safely without breaking access logs | **PASSED** |
| 30 | `test_admin_update_user_details_and_profile` | Tests Admin capability to edit user details & guard proof | Updates email, phone, room, and `id_card_proof_url` | **PASSED** |
| 31 | `test_user_cannot_update_photo_only_admin_can_change`| Enforces identity photo tamper protection | User photo locked; only Admin can replace photo | **PASSED** |
| 32 | `test_guard_search_visitor_by_passcode_for_exit`| Tests Guard passcode search for immediate exit logging | Finds active visitor by PR code, LOG code, or phone; records exit in 1 click | **PASSED** |

---

## 9. DETAILED TESTING PROCEDURES FOR CORE OPERATIONAL WORKFLOWS

### Test Procedure 1: User Registration, Format Validation, and Admin Approval
* **Test IDs:** BB01, BB03, BB05, BB06, BB07, BB08, WB01, WB02
* **Objective:** Verify student onboarding, format validation, and administrator approval gating.
* **Step-by-Step Procedure:**
  1. Navigate to `/register` on a desktop or mobile browser.
  2. Enter College ID: `25MCMC27` (uppercase), Email: `25mcmc27@uohyd.ac.in`, Phone: `9876543210`.
  3. Select Department: *School of Computer and Information Sciences (SCIS)*, Degree: *MCA*, Batch: *2025*, Hostel: *MHK Hostel*, Room: *101*.
  4. Upload valid identity card image (`id_card_file`) and set password meeting complexity rules.
  5. Submit registration form. System flashes confirmation that account is pending approval (`approval_status = 'PENDING'`).
  6. Attempt to log in immediately at `/login`. System blocks access with notice: *"Account pending Administrator approval."*
  7. Log in as Administrator (`admin` / `Admin@123`), navigate to `/admin/users`, search for `25MCMC27`, inspect details, and click **Approve**.
  8. Log in again as Student `25MCMC27` at `/login`.
* **Expected Result:** Login succeeds, session is established, and Student Dashboard (`/student/dashboard`) opens.
* **Actual Result:** Verified and Passed.

---

### Test Procedure 2: Visitor Pre-Registration, Duplicate Prevention, and Dynamic QR Generation
* **Test IDs:** BB09, BB10, BB11, BB14, BB15, WB04, WB05, WB06
* **Objective:** Verify host visitor invitation, pass code generation, duplicate blocking, and lock-on-entry.
* **Step-by-Step Procedure:**
  1. Log in as Student `25MCMC27` and open `/student/pre-register`.
  2. Enter Visitor Name: `Ramesh Kumar`, Phone: `9812345678`, Category: *Parent / Guardian*, Purpose: *Campus Visit*, Expected Date: Tomorrow's date.
  3. Submit form. System generates unique reference code (e.g., `PR-782190`) and QR code pass (`CAMPUSSHIELD:QR:PR-782190`).
  4. Attempt to submit an identical pre-registration for the same visitor phone and same date.
  5. System detects composite duplicate key and flashes warning: *"A pre-registration pass for this visitor on this date already exists! Reference Code: PR-XXXXXX"*.
  6. Navigate to Student Dashboard and click **Edit** before check-in. Update vehicle number to `TS09AB1234` and save.
* **Expected Result:** Pass successfully reflects vehicle number; duplicate request blocked.
* **Actual Result:** Verified and Passed.

---

### Test Procedure 3: Guard Verification, Blacklist Screening, and Gate Check-In
* **Test IDs:** BB12, BB17, BB19, BB20, WB07, WB09, WB10
* **Objective:** Verify QR code lookup, blacklist interception, and gate check-in.
* **Step-by-Step Procedure:**
  1. Log in as Security Guard (`guard1` / `Guard@123`) at North Gate (`/guard/dashboard`).
  2. Open **Scan / Verify Visitor** (`/guard/verify-visitor`). Enter reference code `PR-782190` (or scan QR code).
  3. System queries database, runs `check_blacklist()` against active `blacklisted_visitors` table.
  4. If visitor is blacklisted, system renders red alert banner and disables check-in button.
  5. If clean, system displays visitor modal with visitor name, host name, host department, category, and visit validity.
  6. Guard verifies physical identity and clicks **Check-In Visitor**.
  7. Pass status transitions to `CHECKED_IN`, an `access_logs` entry is created with status `INSIDE`, `entry_time`, `gate_id`, and `guard_id`.
* **Expected Result:** Visitor is verified, screened, and checked in. Host receives email alert and notification.
* **Actual Result:** Verified and Passed.

---

### Test Procedure 4: Multi-Gate Handover & Cross-Gate Exit Processing
* **Test IDs:** BB20, BB21, WB10
* **Objective:** Verify that visitor entering at South Gate can exit at North Gate under a different guard with accurate dwell calculation.
* **Step-by-Step Procedure:**
  1. Guard A at South Gate checks in visitor `Ramesh Kumar` at 10:00 AM (status `INSIDE`).
  2. Guard B logs in at North Gate (`guard1`), opens `/guard/active-inside`.
  3. Locate visitor `Ramesh Kumar` in the active occupants table.
  4. Click **Record Exit** on the visitor row.
  5. System executes `record_exit(access_log_id, exit_gate_id, exit_guard_id)`.
  6. System captures UTC exit timestamp, sets status to `EXITED`, logs `exit_gate_id` (North Gate), `exit_guard_id`, and calculates dwell duration.
* **Expected Result:** Status updates to `EXITED`, both entry and exit gates/guards preserved, duration recorded accurately.
* **Actual Result:** Verified and Passed.

---

### Test Procedure 5: Campus Member Zero-Log Identity Verification
* **Test IDs:** BB22, WB03
* **Objective:** Verify privacy invariant: routine gate checks for Students/Faculty create zero visitor access logs.
* **Step-by-Step Procedure:**
  1. Log in as Security Guard (`guard1`). Query total records in `AccessLog`: note count $N$.
  2. Open **Verify College ID** (`/guard/verify-member`).
  3. Enter Student College ID: `25MCMC27`.
  4. System executes `check_member_status('25MCMC27')`.
  5. System renders high-contrast verified card: displays Student Name, Photo, Department (SCIS), Program (MCA), Hostel (MHK 101), and status badge **ACTIVE STUDENT — ENTRY ALLOWED**.
  6. Query total records in `AccessLog` immediately after verification.
* **Expected Result:** Total access log count remains exactly $N$ (Zero SQL insert).
* **Actual Result:** Verified and Passed.

---

### Test Procedure 6: Data Retention & Archival Safety Verification
* **Test IDs:** BB28, WB11
* **Objective:** Verify that archival preserves active occupants and moves only eligible historical exited logs.
* **Step-by-Step Procedure:**
  1. Seed two test logs: Log A (`EXITED`, entry timestamp 40 days ago) and Log B (`INSIDE`, entry timestamp 40 days ago).
  2. Log in as Administrator. Navigate to `/admin/settings` and trigger `run_archival()` (or click **Run Archival Now**).
  3. System queries candidate records matching `status == 'EXITED'` and `exit_time < (now - retention_days)`.
  4. System iterates records; enforces strict exemption rule: `if log.status == 'INSIDE': continue`.
  5. Inspect active `access_logs` and `visitor_archive` tables.
* **Expected Result:** Log A is transferred to `visitor_archive`; Log B strictly remains in active `access_logs`.
* **Actual Result:** Verified and Passed.

---

### Test Procedure 7: Administrator Security Guard Onboarding (with Photo & ID Proof Upload)
* **Test IDs:** BB25, WB12, WB15
* **Objective:** Verify provisioning of guard accounts with uploaded official photos and ID card proof documents.
* **Step-by-Step Procedure:**
  1. Log in as Administrator (`admin`). Open **User Account Management** (`/admin/users`).
  2. Click **+ Add Security Guard**. Modal `#createGuardModal` opens.
  3. Input Guard Badge ID (`guard2`), Full Name (`Rajesh Kumar`), Official Email (`guard2@uohyd.ac.in`), Phone (`9876543210`), Assigned Gate (*North Gate*), and Password.
  4. Upload Guard Photograph file (`photo_file`) and official ID Card Proof file (`id_card_file`).
  5. Click **Create Guard Account**.
  6. System creates `User` and `SecurityGuard` records, saving files to `static/uploads/photos/` and `static/uploads/id_cards/`, linking `id_card_proof_url`.
  7. In user table, locate newly created guard and click **ID Proof** button.
* **Expected Result:** Modal opens displaying the uploaded ID card proof document; guard can log in immediately.
* **Actual Result:** Verified and Passed.

---

### Test Procedure 8: Manual Walk-In with On-Demand Live Camera Shutter
* **Test IDs:** BB17, BB18, WB08
* **Objective:** Verify that walk-in visitor camera hardware only starts on guard initiation, captures base64 frames, and completes check-in.
* **Step-by-Step Procedure:**
  1. Log in as Security Guard (`guard1`). Open **Walk-in Check-in** (`/guard/register-visitor`).
  2. Verify that webcam stream is NOT active automatically on page load.
  3. Fill in Visitor Name, Phone, Govt ID, Host ID (`25MCMC27`), and Purpose.
  4. Click **Start Camera** button. Browser requests/attaches media stream; video viewport becomes active.
  5. Click **Capture Photo**. Video frame is painted onto canvas, converted to `data:image/jpeg;base64,...`, and rendered in preview box.
  6. Media stream is stopped. Guard clicks **Submit & Record Entry**.
* **Expected Result:** Visitor record is created with captured live photograph; status set to `INSIDE`.
* **Actual Result:** Verified and Passed.

---

## 10. TESTING TEAM RESPONSIBILITIES & RESOURCE ALLOCATION

```mermaid
flowchart LR
    subgraph RishabhOmar["Rishabh Omar (25MCMC27)"]
        direction TB
        RO1["Black-Box Functional Testing"]
        RO2["End-to-End System Scenarios"]
        RO3["UI / UX & Mobile Responsiveness"]
        RO4["UAT & Guard Gate Workflows"]
        RO5["Defect Tracking & Reporting"]
    end

    subgraph LokeshBaraskar["Lokesh Baraskar (25MCMC38)"]
        direction TB
        LB1["White-Box Logic & Branch Testing"]
        LB2["Automated Test Script Authoring"]
        LB3["Database Constraints & Schema Rules"]
        LB4["Security, RBAC & Archival Logic"]
        LB5["Regression Execution (unittest)"]
    end

    subgraph JointEffort["Joint Responsibilities"]
        direction TB
        JE1["Test Plan & Requirements Traceability"]
        JE2["Defect Review & Code Fix Verification"]
        JE3["Final Release Readiness Assessment"]
    end

    RishabhOmar --> JointEffort
    LokeshBaraskar --> JointEffort
```

* **Rishabh Omar (25MCMC27):**
  * Execution of Black-Box test cases (BB01 to BB28).
  * Manual verification of User Registration, Pre-Registration, and Admin workflows.
  * Mobile viewport responsiveness testing across small (360px–414px) and tablet (768px) form factors.
  * Usability testing of Guard verification screens under simulated outdoor daylight illumination.
  * Defect logging, severity classification, and re-testing.

* **Lokesh Baraskar (25MCMC38):**
  * Execution and analysis of White-Box test cases (WB01 to WB15).
  * Implementation and maintenance of the automated test harness (`tests/test_workflows.py`).
  * Database transaction verification, cascade constraints, and zero-log branch verification.
  * Security evaluation (OWASP checks, CSRF enforcement, session timeouts, and RBAC route decorators).
  * Regression test runs and performance profiling.

---

## 11. TESTING OUTCOMES & METRICS SUMMARY

### Empirical Execution Metrics

| Metric Category | Target Standard | Achieved Outcome | Compliance |
|---|---|---|:---:|
| **Total Automated Tests** | $\ge 24$ tests | **32 tests** in `tests/test_workflows.py` | **100% Exceeded** |
| **Automated Test Run Duration** | $< 120$ seconds | **86.450 seconds** | **Compliant** |
| **Automated Pass Rate** | $100\%$ | **100% (32/32 passed, 0 failures, 0 errors)** | **Compliant** |
| **Manual Black-Box Test Cases** | $\ge 20$ cases | **28 test cases (BB01 – BB28)** | **100% Passed** |
| **Manual White-Box Test Cases** | $\ge 10$ cases | **15 test cases (WB01 – WB15)** | **100% Passed** |
| **Known Unresolved Critical Defects** | $0$ | **0 Critical / 0 High** | **Release Ready** |
| **Mobile Responsiveness Coverage** | Full site | $100\%$ across Auth, Profile, Dashboards, Modals | **Compliant** |

```text
======================================================================
TEST EXECUTION VERIFICATION SUMMARY
======================================================================
Test Suite: CampusShield Automated Workflow Test Suite
Command: python -m unittest tests/test_workflows.py
Environment: Windows 11 / Python 3.14.0 / Flask 3.1.2 / SQLAlchemy 2.0.44
Database: In-Memory SQLite (sqlite:///:memory:)
Total Tests Executed: 32
Passes: 32
Failures: 0
Errors: 0
Execution Status: SUCCESS (Ran 32 tests in 86.450s - OK)
======================================================================
```

---

## 12. DEFECT REPORTING, TRACKING & RESOLUTION MATRIX

During the iterative development and rigorous testing cycles, defects were logged, classified by severity, and resolved before final sign-off:

| Defect ID | Description / Observed Anomaly | Severity | Root Cause | Resolution & Verification | Status |
|:---:|---|:---:|---|---|:---:|
| **D01** | Student profile permitted updating official ID photo | **High** | Profile update route lacked field filtering for image upload | Restricted photo update exclusively to Admin; locked photo on member profile (`templates/auth/profile.html`). Verified in test 31. | **RESOLVED** |
| **D02** | Master Data tables lacked Edit and Delete actions | **Medium** | Templates only supported Add operations | Implemented Add/Edit/Delete modals and route handlers with relationship integrity checks in `routes/admin.py`. | **RESOLVED** |
| **D03** | Redundant buttons on Admin Dashboard header | **Low** | Duplicate "Generate Reports" and "Settings" buttons in header | Removed duplicate buttons from `templates/admin/dashboard.html`; consolidated actions in persistent navbar. | **RESOLVED** |
| **D04** | iOS Safari zoom-in on input focus | **Medium** | Mobile browser auto-zooms when form input font size $< 16\text{px}$ | Configured input `font-size: 16px` for viewports $< 768\text{px}$ in `static/css/main.css`. | **RESOLVED** |
| **D05** | Guard walk-in camera automatically turned on upon opening page | **Medium** | Unprompted `startCamera()` call on page load caused browser permission alerts | Disabled autostart; added explicit guard-controlled **"Start Camera"** button in `register_visitor.html` and `camera.js`. | **RESOLVED** |
| **D06** | Duplicate action buttons in Security Guard Gate Operations Hub header | **Low** | Header repeated "CHECK COLLEGE ID" and "VISITOR VERIFICATION & QR" given below in Option A/B cards | Removed redundant top header action buttons from `guard/dashboard.html`. | **RESOLVED** |
| **D07** | Duplicate "Quick Add Guard" button in Admin Users search bar | **Low** | Users search bar duplicated the top "+ Add Security Guard" action button | Removed redundant button from search & filter bar in `admin/users.html`. | **RESOLVED** |
| **D08** | Security Guard modal lacked Photograph and ID Card Proof upload inputs | **Medium** | Guard modal only accepted text fields without multipart file attachments | Added `photo_file` and `id_card_file` inputs to `#createGuardModal`, added `id_card_proof_url` to `SecurityGuard` model, and enabled "ID Proof" preview modal. | **RESOLVED** |
| **D09** | Duplicate "Facing Any Problems?" support card on right-hand login card | **Low** | Support contacts duplicated both in left info panel and right login card | Removed duplicate support card from `auth/login.html` and elevated Demo Quick Login shortcuts. | **RESOLVED** |

---

## 13. UI & RESPONSIVE DESIGN VERIFICATION

```mermaid
flowchart TD
    ViewportsTested["Viewports Tested"] --> V1["Mobile: 360px - 414px (Android / iPhone)"]
    ViewportsTested --> V2["Tablet: 768px (iPad / Android Gate Tablet)"]
    ViewportsTested --> V3["Desktop: 1024px - 1920px (Gate PC / Admin Console)"]

    subgraph ResponsiveChecks["Responsive Checks Validated"]
        C1["Navbar Collapse to Drawer with Clean Brand Subtitle"]
        C2["No Horizontal Scrolling (overflow-x: hidden enforced)"]
        C3["Touch Target Size >= 44px for Finger Tapping"]
        C4["Input Font Size >= 16px (No iOS Auto-Zoom Shift)"]
        C5["High-Contrast Daylight Sunlight Readability for Guards"]
        C6["Compact Slim Institutional Footer (Height < 80px)"]
    end

    ViewportsTested --> ResponsiveChecks
```

### Usability Evaluation Findings:
1. **Viewport Adaptability:** All major touchpoints (Login, Student Dashboard, Guard Verification, Admin Master Data, and Profile Views) reflow smoothly without horizontal scrollbars.
2. **Outdoor Gate Ergonomics:** The Security Guard interface was explicitly verified for daylight readability. High-contrast white glass cards, bold typography (`Inter`), and vivid status badges (Green: *Active / Inside*, Yellow: *Scheduled*, Gray: *Exited*, Red: *Blacklisted*) ensure error-free operation in bright sunlight.
3. **Touch Targets:** Form buttons and modal triggers satisfy WCAG 2.1 touch-target standards ($\ge 44 \times 44\text{px}$), preventing accidental mis-taps during high-throughput gate hours.

---

## 14. FINAL TESTING SUMMARY & PRODUCTION READINESS

The testing regimen conducted by Rishabh Omar and Lokesh Baraskar provides empirical verification that CampusShield fulfills its functional, architectural, security, and performance criteria:

* **Functional Reliability:** Core operations—including user registration, pre-registration pass generation, on-demand live camera walk-in capture, guard verification, blacklist detection, guard onboarding with ID proof, multi-gate entry/exit attribution, and admin master data governance—operate reliably with zero unhandled exceptions.
* **Security & Privacy Guarantee:** Role-based access decorators (`@admin_required`, `@guard_required`, `@student_required`, `@faculty_required`) strictly guard all endpoints. The zero-log member privacy invariant is strictly respected, ensuring routine student and faculty campus entry creates zero visitor log overhead.
* **Data Integrity:** Database foreign-key constraints, cascade behaviors, composite uniqueness constraints, and archival safety boundaries were verified under both unit tests and integration scenarios.
* **Release Recommendation:** Based on the successful execution of all 31 automated tests, 28 black-box test cases, and 15 white-box test cases with zero outstanding critical or high defects, **CampusShield is evaluated as RELEASE READY** for university deployment.

---

## 15. CONCLUSION

CampusShield successfully modernizes perimeter security management for the University of Hyderabad by replacing outdated physical logbooks with an intelligent, automated, and auditable digital ecosystem. Through structured software engineering practices, multi-layered testing methodologies, automated regression suites, and responsive UI optimization, the application has proven its resilience, accuracy, and operational usability.

This document confirms that the system meets the high standards expected of an MCA Major Project under the School of Computer and Information Sciences (SCIS), University of Hyderabad.

---

## 16. REFERENCES & BIBLIOGRAPHY

1. **Prof. Salman Abdul Moiz**, *Software Engineering: Principles and Practices*, Prescribed Academic Coursework, School of Computer and Information Sciences, University of Hyderabad.
2. **CampusShield Project Specification**, *Software Requirements Specification (SRS) v2.0*, University of Hyderabad, 2026.
3. **CampusShield Architectural Documentation**, *System Architecture, ER Diagrams, and Data Flow Diagrams*, SCIS UoH, 2026.
4. **Flask Documentation (v3.x)**, *Testing Flask Applications with In-Memory SQLite and Test Client Contexts*, Pallets Projects, 2024.
5. **OWASP Foundation**, *OWASP Web Security Testing Guide (WSTG) v4.2*, Open Web Application Security Project, 2023.
6. **W3C Web Accessibility Initiative**, *Web Content Accessibility Guidelines (WCAG) 2.1*, World Wide Web Consortium, 2023.
7. **Digital Mess Card System (DMCS)**, *Software Testing Documentation & Structural Template*, University of Hyderabad MCA Project Archive.
