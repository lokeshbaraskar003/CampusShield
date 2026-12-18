# System Architecture Document
## CampusShield - Smart Campus Visitor & Entry Portal

**Course:** Master of Computer Applications (MCA) Major Project  
**Department:** School of Computer and Information Sciences (SCIS)  
**Organisation:** University of Hyderabad  
**Authors:** Rishabh Omar (25MCMC27) & Lokesh Baraskar (25MCMC38)  
**Project Guide & Supervisor:** Dr. Naveen Nekuri Sir  
**Document Version:** 2.0 (Post-Execution & Verified)  
**Date:** November 2026  

---

## 1. System Overview

CampusShield is built upon a 3-Tier Web Application Architecture separating Presentation Layer, Application Business Logic Layer, and Relational Data Persistence Layer.

```mermaid
graph TD
    subgraph Client Layer
        Browser[Client Web Browsers / Devices at Gates]
        Mobile[Mobile Browsers - Students & Faculty]
    end

    subgraph Infrastructure / Web Tier
        Nginx[Nginx Reverse Proxy & SSL]
        Gunicorn[Gunicorn WSGI Application Server]
    end

    subgraph Application Tier (Flask Backend)
        AuthMod[Authentication & RBAC Module]
        MemberVerif[Student/Faculty Verification Engine]
        VisitorMod[Visitor Registration & Pre-Reg Module]
        OccupancyMod[Real-time Occupancy & Exit Engine]
        ArchiveMod[Archival & Retention Engine]
        AuditMod[Audit & Notification Logger]
    end

    subgraph Database Tier
        Postgres[(PostgreSQL Relational Database)]
        MasterTables[(Master Tables: Users, Members, Hostels, Gates)]
        LogTables[(Transaction Tables: Access Logs, Visitors, Pre-Reg)]
        ArchiveTables[(Historical Archive Tables)]
    end

    Browser -->|HTTPS| Nginx
    Mobile -->|HTTPS| Nginx
    Nginx --> Gunicorn
    Gunicorn --> AuthMod
    AuthMod --> MemberVerif
    AuthMod --> VisitorMod
    AuthMod --> OccupancyMod
    MemberVerif --> Postgres
    VisitorMod --> Postgres
    OccupancyMod --> Postgres
    ArchiveMod --> ArchiveTables
    AuditMod --> LogTables
```

---

## 2. Technology Stack Breakdown

```
┌────────────────────────────────────────────────────────────────────────┐
│                          PRESENTATION TIER                             │
│  - Jinja2 HTML5 Templates with Bootstrap 5 Grid                       │
│  - Vanilla CSS3 (Custom Glassmorphism Design System)                   │
│  - Vanilla JavaScript (Fetch API, WebRTC Camera Snapshot API)           │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ AJAX / HTTP Requests
┌───────────────────────────────────▼────────────────────────────────────┐
│                         APPLICATION TIER                               │
│  - Python 3.10+ & Flask 3.x Framework                                  │
│  - Flask-Login (Session & Role Management)                             │
│  - Flask-Mail (SMTP Notification Dispatcher)                           │
│  - Flask-SQLAlchemy ORM Data Abstraction Layer                         │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ Parameterized SQL
┌───────────────────────────────────▼────────────────────────────────────┐
│                          PERSISTENCE TIER                              │
│  - PostgreSQL 14+ Relational Database Engine                           │
│  - Indexed Tables for College ID, Phone, Entry Time, Status            │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Subsystem Component Architecture

### 3.1 Member Verification & Visual Match Engine (Zero-Log Privacy)
1. Guard enters Student/Faculty College ID (`25MCMC27` or `UOH-FAC-101`).
2. Flask route invokes `MemberService.lookup_by_college_id()`.
3. SQLAlchemy queries `students` / `faculty` join `departments` join `hostels`.
4. Returns profile object with high-resolution `photo_url` and enrollment status.
5. Frontend renders profile modal with photograph for guard physical visual check.
6. Guard confirms identity match -> System displays *"Active Student – Entry Allowed"* (or *"Active Faculty – Entry Allowed"*).
7. **Privacy Policy Enforced:** Zero entry/exit records are logged in `access_logs`. Institutional member movements are strictly privacy-protected.

### 3.2 Visitor Pre-Registration & Gate Check-in Engine
1. Host logs into Student/Faculty portal and submits visitor details.
2. System generates unique reference code `PR-XXXXXX` and stores record in `pre_registrations` table with status `APPROVED`.
3. System triggers email notification to host via `NotificationService` and generates dynamic QR pass.
4. When visitor arrives, Guard searches `PR-XXXXXX` or scans QR pass.
5. Guard approves entry -> System converts pre-registration into active `access_logs` entry with status `INSIDE`.

### 3.3 Data Archival Engine (`archive_service.py`)
1. Scheduled background trigger or Admin click invokes `run_archival()`.
2. Reads `retention_period_days` setting from `system_settings` table (default: 30 days).
3. Queries completed `access_logs` where `status = 'EXITED'` and `exit_time < NOW() - 30 days`.
4. Iterates eligible candidate records and verifies safety condition (`status != 'INSIDE'`).
5. Moves historical log rows into `visitor_archive` table and removes them from primary `access_logs` table.
6. Writes audit record in `audit_logs` table.

### 3.4 On-Demand WebRTC Camera Subsystem (`camera.js`)
1. Guard accesses manual walk-in registration form at `/guard/register-visitor`.
2. Camera hardware remains in low-power idle mode (no unsolicited browser media stream polling).
3. Guard clicks **"Start Camera"** button -> invokes `navigator.mediaDevices.getUserMedia({ video: true })` and attaches stream to `<video id="video">`.
4. Guard clicks **"Capture Photo"** -> draws video frame onto hidden `<canvas>`, extracts `image/jpeg` base64 data URI, renders thumbnail preview, and stores payload in `<input type="hidden" name="photo_data">`.
5. Guard clicks **"Stop Camera"** or submits form -> media tracks automatically stopped via `track.stop()`.

### 3.5 Security Guard Onboarding Subsystem
1. Admin opens User Account Management (`/admin/users`) and clicks **"+ Add Security Guard"**.
2. Modal `#createGuardModal` captures Badge ID, Full Name, Official Email, Phone, Assigned Gate, and Password.
3. Form accepts multipart uploads:
   - **Guard Photograph** (`photo_file`) -> validated and stored in `app/static/uploads/photos/`.
   - **Guard ID Card / Proof Document** (`id_card_file`) -> validated and stored in `app/static/uploads/id_cards/`.
4. Route handler creates `User` and `SecurityGuard` records with URLs mapped to `photo_url` and `id_card_proof_url`.
5. Guard details, photograph, and ID card proof document are immediately viewable across user management tables, detail modals, and verification cards.
