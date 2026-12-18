# Use Case Specifications
## CampusShield - Smart Campus Visitor & Entry Portal

**Course:** Master of Computer Applications (MCA) Major Project  
**Department:** School of Computer and Information Sciences (SCIS)  
**Organisation:** University of Hyderabad  
**Authors:** Rishabh Omar (25MCMC27) & Lokesh Baraskar (25MCMC38)  
**Project Guide & Supervisor:** Dr. Naveen Nekuri Sir  
**Document Version:** 2.0 (Post-Execution & Verified)  
**Date:** November 2026

---

## 1. System Use Case Diagram

```mermaid
graph LR
    subgraph Actors
        Admin[Administrator]
        Guard[Security Guard]
        Student[Student]
        Faculty[Faculty]
    end

    subgraph CampusShield System
        UC1((UC-01: Authenticate User))
        UC2((UC-02: Check College ID & Verify Photo))
        UC3((UC-03: Host Pre-Register Visitor))
        UC4((UC-04: Manual Walk-in Check-in with On-Demand Camera))
        UC5((UC-05: Record Campus Exit))
        UC6((UC-06: Security Blacklist Enforcement))
        UC7((UC-07: Generate Reports & Export CSV))
        UC8((UC-08: Execute Data Retention Archival))
        UC9((UC-09: Onboard Guard with Photo & ID Proof))
    end

    Admin --> UC1
    Admin --> UC6
    Admin --> UC7
    Admin --> UC8
    Admin --> UC9

    Guard --> UC1
    Guard --> UC2
    Guard --> UC4
    Guard --> UC5

    Student --> UC1
    Student --> UC3

    Faculty --> UC1
    Faculty --> UC3
```

---

## 2. Exhaustive Use Case Specifications

### Use Case UC-01: Authenticate User & Role Authorization

| Field | Details |
|---|---|
| **Use Case ID** | UC-01 |
| **Use Case Name** | Authenticate User Credentials & Assign Session Role |
| **Primary Actor** | Student, Faculty, Security Guard, Administrator |
| **Description** | Authenticates user using unique identifier and password, assigning appropriate RBAC permissions. |
| **Pre-Conditions** | User account is registered and active. User is on login page. |
| **Post-Conditions** | Encrypted session cookie created, user redirected to role-specific dashboard. |

#### Main Success Scenario (MSS):
1. User navigates to `/auth/login`.
2. User enters Username / College ID and Password.
3. System fetches user record (`User.query.filter_by(username=...)`).
4. System verifies password hash using Werkzeug/Bcrypt salted hash validation.
5. Account status checked (`is_active == True` and `approval_status == 'APPROVED'`).
6. System logs audit event `LOGIN` and redirects user to dashboard (`admin.dashboard`, `guard.dashboard`, `student.dashboard`, or `faculty.dashboard`).

#### Alternate Flows:
- **4a. Invalid Password:** System displays alert: *"Invalid Credentials"*.
- **5a. Account Pending Approval:** System blocks login and displays: *"Account status is PENDING APPROVAL by Admin"*.
- **5b. Account Inactive:** System displays: *"Account Inactive. Contact Administrator"*.

---

### Use Case UC-02: Check College ID & Physical Visual Match

| Field | Details |
|---|---|
| **Use Case ID** | UC-02 |
| **Use Case Name** | Verify Student / Faculty College ID & Perform Physical Visual Photo Comparison |
| **Primary Actor** | Security Guard |
| **Description** | Guard verifies an arriving Student or Faculty member by entering their College ID Number, displaying the official database photograph for visual comparison, and approving entry. |
| **Pre-Conditions** | Guard logged into Security Guard Dashboard. Member physically present at gate booth. |
| **Post-Conditions** | Status checked (Active / Inactive), system displays "Active Student/Faculty – Entry Allowed", and 0 entry/exit transaction logs are saved in the database. |

#### Main Success Scenario (MSS):
1. Member arrives at campus gate and states College ID Number (e.g. `25MCMC27`).
2. Guard types College ID into the verification search bar and clicks **Check Status**.
3. Flask backend queries database (`Student.query.filter_by(...)`) and retrieves registered profile.
4. System displays College ID, Full Name, Department, Degree/Designation, Hostel/Room, Account Status, and official Photograph.
5. Guard visually compares the displayed photograph and profile details with the person present.
6. Guard confirms physical identity match.
7. System displays green confirmation banner: *"Active Student – Entry Allowed"* (or *"Active Faculty – Entry Allowed"*). As per system policy, zero entry/exit transaction logs are created in the database for students or faculty members.

#### Alternate Flows:
- **3a. College ID Not Found:** System displays red banner: *"College ID Not Found"*. Access denied.
- **3b. Account Inactive:** System displays red banner: *"Inactive Student – Entry Denied"*. Access denied. Event logged in audit log.
- **5a. Physical Photograph Mismatch:** Guard determines person does not match displayed photograph. Guard clicks **Deny Access - Photo Mismatch**. Security alert logged.

---

### Use Case UC-03: Host Pre-Register Visitor (With Duplicate Protection)

| Field | Details |
|---|---|
| **Use Case ID** | UC-03 |
| **Use Case Name** | Host Pre-Register Expected Visitor |
| **Primary Actor** | Student / Faculty Member |
| **Description** | Host member logs into portal and registers expected visitor prior to arrival to enable fast gate QR check-in. Includes duplicate pass protection. |
| **Pre-Conditions** | Student or Faculty member is authenticated with an active account. |
| **Post-Conditions** | Unique reference code (`PR-XXXXXX`) and digital QR pass generated; duplicate submissions blocked. |

#### Main Success Scenario (MSS):
1. User navigates to **Pre-Register Visitor** page on dashboard.
2. User enters Visitor Name, Phone Number, Relationship, Category, Visit Date, and Purpose.
3. User clicks **Generate Pre-Registration Code**.
4. Client-side script disables submit button immediately and shows spinner (*"Generating Pass..."*).
5. Backend checks if an active pass for `(created_by_user_id, visitor_phone, visit_date)` already exists.
6. Backend generates unique Reference Code (`PR-XXXXXX`), inserts `pre_registrations` record, and returns pass details.
7. System displays Reference Code and QR Pass for host to share with visitor.

#### Alternate Flows:
- **5a. Duplicate Pass Attempt:** Backend detects existing pass for same visitor phone and visit date. System blocks creation and flashes warning: *"A pre-registration pass for this visitor on this date already exists! Reference Code: PR-XXXXXX"*. Redirects to dashboard.

---

### Use Case UC-04: Manual Visitor Walk-in & On-Demand WebRTC Camera Snapshot

| Field | Details |
|---|---|
| **Use Case ID** | UC-04 |
| **Use Case Name** | Manual Walk-in Check-in with On-Demand Live WebRTC Camera Photo Capture |
| **Primary Actor** | Security Guard |
| **Description** | Security guard manually registers unannounced visitor or delivery driver, initiates on-demand camera, captures WebRTC photo, cross-checks security blacklist, and records entry. |
| **Pre-Conditions** | Guard logged in. Visitor present at gate booth. |
| **Post-Conditions** | If clean, `access_logs` entry created with status `INSIDE`; if blacklisted, entry blocked with red alert. |

#### Main Success Scenario (MSS):
1. Visitor arrives without pre-registration code. Guard opens **Walk-in Check-in** form (`/guard/register-visitor`).
2. Camera hardware stays idle (no automated browser stream activation).
3. Guard enters Visitor Name, Phone, Govt ID Type/Number, Host College ID, and Vehicle Number.
4. Guard clicks **Start Camera** button to power on the webcam feed.
5. Guard positions visitor and clicks **Capture Photo** to take a live photo snapshot. Camera stream shuts down cleanly or guard clicks **Stop Camera**.
6. Guard clicks **Submit Entry**.
7. System cross-checks Phone, Name, and Govt ID against `blacklisted_visitors` table.
8. Visitor is clean. System creates `access_logs` entry with status `INSIDE` and UTC server timestamp.
9. System displays green confirmation banner: *"Visitor Check-in Approved (LOG-XXXXXX)"*.

#### Alternate Flows:
- **4a. Camera Hardware Permission Denied:** Browser displays permission alert. Guard can re-trigger "Start Camera" or submit with manual physical ID verification notes.
- **7a. Visitor Blacklisted Match:** System detects Phone or Govt ID in blacklist table. System blocks check-in, plays alert sound, and displays red security banner: *"VISITOR BLACKLISTED – REASON: Unauthorized entry attempt. DO NOT GRANT ENTRY"*. Event logged in security audit table.

---

### Use Case UC-05: Record Campus Exit & Total Duration Calculation

| Field | Details |
|---|---|
| **Use Case ID** | UC-05 |
| **Use Case Name** | Record Visitor Campus Exit & Compute Stay Duration |
| **Primary Actor** | Security Guard |
| **Description** | Security guard records visitor departure from active `INSIDE` list, updating status to `EXITED` and calculating duration. |
| **Pre-Conditions** | Visitor recorded in database with status `INSIDE`. |
| **Post-Conditions** | `access_logs` entry updated with exit timestamp, exit gate ID, duration in minutes, and status `EXITED`. |

#### Main Success Scenario (MSS):
1. Visitor arrives at exit gate. Guard opens **Active Occupants (Inside Campus)** list.
2. Guard searches visitor by Name, Phone, or Reference Code.
3. Guard locates record and clicks **Record Exit**.
4. System fetches server UTC time, updates `exit_time`, sets status to `EXITED`, and computes total stay duration (`exit_time - entry_time`).
5. System displays confirmation message showing total visit duration.

---

### Use Case UC-08: Execute Automated Data Archival Engine

| Field | Details |
|---|---|
| **Use Case ID** | UC-08 |
| **Use Case Name** | Execute Data Retention Archival Worker |
| **Primary Actor** | Automated Background Cron / Administrator |
| **Description** | Automated service migrates completed `EXITED` logs older than retention period (default 30 days) to `visitor_archive` table while preserving active `INSIDE` occupants. |
| **Pre-Conditions** | System setting `retention_period_days` configured. |
| **Post-Conditions** | Completed historical logs moved to archive storage; active `INSIDE` occupants strictly retained. |

#### Main Success Scenario (MSS):
1. Archival task (`archive_service.py`) is invoked.
2. Service reads `retention_period_days` setting from database (default: 30 days).
3. Service queries `access_logs` records where `status = 'EXITED'` and `exit_time < NOW() - retention_days`.
4. Service iterates candidate records, applying safety exemption check (`status != 'INSIDE'`).
5. Service copies historical rows into `visitor_archive` table and deletes them from primary `access_logs`.
6. Service writes audit summary entry into `audit_logs` table.

---

### Use Case UC-09: Administrator Onboards Security Guard (with Photo & ID Proof Upload)

| Field | Details |
|---|---|
| **Use Case ID** | UC-09 |
| **Use Case Name** | Provision Security Guard Account with Photograph & Official ID Proof Document |
| **Primary Actor** | Administrator |
| **Description** | Administrator sets up new security guard credentials, assigns physical campus gate, and uploads guard photo & official government/institutional ID proof. |
| **Pre-Conditions** | Admin is authenticated and on User Account Management page (`/admin/users`). |
| **Post-Conditions** | New `User` and `SecurityGuard` database records created; files stored in uploads directories; guard immediately permitted to log in. |

#### Main Success Scenario (MSS):
1. Admin clicks **"+ Add Security Guard"** button on User Management page.
2. System displays `#createGuardModal` modal with guard profile fields and file upload inputs.
3. Admin inputs Guard Badge ID (e.g. `guard2`), Full Name, Official Email, Phone Number, selects Assigned Gate (`North Gate` or `South Gate`), and assigns initial password.
4. Admin selects a Photograph file (`photo_file` — `.jpg`, `.jpeg`, `.png`, `.webp`).
5. Admin selects an ID Card Proof file (`id_card_file` — `.pdf`, `.jpg`, `.jpeg`, `.png`).
6. Admin clicks **"Create Guard Account"**.
7. System validates file extensions, hashes password, saves files to `static/uploads/photos/` and `static/uploads/id_cards/`, and persists database records.
8. System logs administrative audit record and renders green success message.
9. Guard row appears in the user table with active status, viewable photo, and clickable **"ID Proof"** preview button.

#### Alternate Flows:
- **7a. Duplicate Badge or Username:** System blocks creation and flashes: *"Username or Badge ID already exists"*.
- **7b. Invalid File Type:** System rejects file and displays format validation error.
