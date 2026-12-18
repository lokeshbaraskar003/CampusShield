# Software Requirements Specification (SRS)
## CampusShield - Smart Campus Visitor & Entry Portal

**Course:** Master of Computer Applications (MCA) Major Project  
**Department:** School of Computer and Information Sciences (SCIS)  
**Organisation:** University of Hyderabad  
**Authors:** Rishabh Omar (25MCMC27) & Lokesh Baraskar (25MCMC38)  
**Project Guide & Supervisor:** Dr. Naveen Nekuri Sir  
**Document Version:** 2.0 (Post-Execution & Verified)  
**Date:** November 2026  

---

## 1. Introduction

### 1.1 Purpose
This Software Requirements Specification (SRS) document provides a comprehensive description of the functional, non-functional, security, and operational requirements for **CampusShield: Smart Campus Visitor & Entry Portal**. CampusShield is engineered specifically for higher education institutions such as the University of Hyderabad to modernize campus access control, automate visitor processing, track campus occupancy in real time, and deliver centralized audit and reporting capabilities.

### 1.2 Scope
CampusShield serves as a centralized, web-based gate entry and visitor administration platform. The system handles access workflows for five major entity categories:
1. **Students** (Hostelers and Day Scholars)
2. **Faculty Members & Staff**
3. **Visitors** (Family, Friends, Official Guests, Guardians)
4. **Delivery Personnel** (Food, Courier, E-commerce, Postal)
5. **Temporary Workers** (Electricians, Plumbers, Technicians, Maintenance Staff, Carpenters)

The software replaces physical log registers with database-driven verification, instant College ID profile lookup with visual photograph comparison, pre-registration by host members, security blacklist matching, automated server-timestamped entry/exit logging, configurable data retention/archival, and email notifications.

### 1.3 Definitions, Acronyms, and Abbreviations
- **SRS:** Software Requirements Specification
- **UoH:** University of Hyderabad
- **RBAC:** Role-Based Access Control
- **ORM:** Object-Relational Mapping (SQLAlchemy)
- **College ID:** Unique student or employee registration identifier issued by the University.
- **Pre-Registration:** The process where a student or faculty member registers expected visitors before their arrival.
- **Active Occupant / INSIDE:** A person currently verified and recorded as inside the physical campus boundaries who has no corresponding exit timestamp.
- **Archival:** Moving completed, historical exit logs beyond a configurable retention period into long-term storage while preserving active records.

---

## 2. Overall Description

### 2.1 Product Perspective
CampusShield is a standalone, web-based platform operating on standard browser interfaces across desktop computers, tablets, and mobile devices deployed at campus security gates. It interfaces with PostgreSQL for relational storage and SMTP for email alerts.

```
       +--------------------------------------------------------+
       |               Security Gate Edge Clients               |
       |  (Desktop / Tablet Web Browsers at Gate 1, South Gate) |
       +---------------------------+----------------------------+
                                   | HTTP / HTTPS
                                   v
       +--------------------------------------------------------+
       |                Nginx WSGI Web Server                   |
       +---------------------------+----------------------------+
                                   | Gunicorn Socket
                                   v
       +--------------------------------------------------------+
       |               Flask Web Backend (Python)               |
       |  - Auth & RBAC  - Verification Engine  - Archival Service|
       +---------------------------+----------------------------+
                                   | SQLAlchemy ORM
                                   v
       +--------------------------------------------------------+
       |               PostgreSQL Relational DB                 |
       |  - Master Data  - Transaction Logs    - Archives       |
       +--------------------------------------------------------+
```

### 2.2 Primary User Roles
The system enforces strict Role-Based Access Control (RBAC) across four authenticated internal roles:

1. **ADMIN (Administrator):** High-level privileges for system configuration, user approvals, master data management (departments, hostels, gates), blacklist control, data retention configuration, audit log analysis, and analytical reporting.
2. **SECURITY GUARD:** Operational interface used at physical campus gates to perform instant Student/Faculty College ID lookups, perform physical visual photo verification, pre-registration code lookups, manual visitor registrations, delivery/worker logs, entry logging, exit recording, and blacklist checks.
3. **STUDENT:** Portal access to view profiles, pre-register personal visitors (family, friends, relatives, guardians), track request statuses, view permitted visitor history, and receive notifications.
4. **FACULTY:** Portal access to view profiles, pre-register academic or personal guests, monitor expected visits, view visitor history, and receive notifications.

### 2.3 Operating Environment
- **Server OS:** Ubuntu 22.04 LTS Server
- **Web Application Framework:** Flask 3.x (Python 3.10+)
- **Database Management System:** PostgreSQL 14+
- **Supported Browsers:** Google Chrome 100+, Mozilla Firefox 100+, Apple Safari 15+, Microsoft Edge 100+
- **Hardware at Gates:** Desktop PC or Tablet with webcam and broadband/Wi-Fi campus network connectivity.

---

## 3. Specific Functional Requirements (FR-01 to FR-21)

### FR-01: User Authentication
- **FR-01.1:** The system **shall** authenticate users using a unique identifier (College ID / Staff ID / Username) and a secure password.
- **FR-01.2:** The system **shall** hash all stored user passwords using Bcrypt algorithm with salt.
- **FR-01.3:** The system **shall** enforce session timeout after 30 minutes of user inactivity.
- **FR-01.4:** The system **shall** lock user access and display a descriptive error message if an account is flagged as inactive.

### FR-02: Role-Based Access Control (RBAC)
- **FR-02.1:** The system **shall** restrict access to web routes and API endpoints strictly according to the logged-in user's assigned role (`ADMIN`, `GUARD`, `STUDENT`, `FACULTY`).
- **FR-02.2:** The system **shall** prevent unauthorized URL manipulation by redirecting unprivileged users to a 403 Forbidden page and logging an audit event.

### FR-03: User Registration
- **FR-03.1:** The system **shall** allow Students and Faculty members to register an account using their official College ID Number, email address, department, and contact details.
- **FR-03.2:** The system **shall** mark newly self-registered accounts as `PENDING_APPROVAL` by default.

### FR-04: Admin User Approval & Activation
- **FR-04.1:** The system **shall** provide an Administrative interface to review pending user registrations.
- **FR-04.2:** The Administrator **shall** have the capability to approve, activate, deactivate, or modify the role of any registered user.
- **FR-04.3:** The system **shall** log all user status changes in the audit table with timestamp and Admin ID.

### FR-05: Student Profile Management
- **FR-05.1:** The system **shall** maintain student profiles containing College ID Number, Full Name, Department, Degree Program, Batch Year, Hostel Name, Room Number, Phone Number, Photo URL, and Campus Status (`INSIDE` / `OUTSIDE`).
- **FR-05.2:** The student **shall** be able to view their complete registered profile details upon logging in.

### FR-06: Faculty Profile Management
- **FR-06.1:** The system **shall** store faculty profiles containing Employee ID, Full Name, Department, Academic Designation, Office Location, Phone Number, Photo URL, and Campus Status.
- **FR-06.2:** The faculty member **shall** be able to view their active profile and contact information.

### FR-07: Student & Faculty College ID Verification (Status Check Only)
- **FR-07.1:** The security guard interface **shall** provide an instant College ID search field ("Check College ID").
- **FR-07.2:** Upon entering a valid College ID, the system **shall** query the database and retrieve the complete profile including photograph, department, degree/designation, and active account status.
- **FR-07.3:** If an active student College ID is matched, the system **shall** display: *"Active Student – Entry Allowed"*.
- **FR-07.4:** If an inactive student College ID is matched, the system **shall** display: *"Inactive Student – Entry Denied"*.
- **FR-07.5:** If an active faculty Employee ID is matched, the system **shall** display: *"Active Faculty – Entry Allowed"*.
- **FR-07.6:** If an inactive faculty Employee ID is matched, the system **shall** display: *"Inactive Faculty – Entry Denied"*.
- **FR-07.7:** The system **shall NOT** create, store, or log any entry or exit transaction record in the database for Students or Faculty members. Database entry/exit transaction logging remains strictly reserved for Visitors.

### FR-08: Visitor Category Support
- **FR-08.1:** The system **shall** categorize incoming visitors into structured types:
  - **Student Visitors:** Family, Friend, Relative, Guardian, Other
  - **Faculty Visitors:** Guest, Family, Friend, Official Visitor, Other
  - **Delivery Personnel:** Courier, Food Delivery, E-commerce, Postal, Other
  - **Temporary Workers:** Electrician, Plumber, Painter, Carpenter, Cleaner, Technician, Maintenance
- **FR-08.2:** The system **shall** require specific fields (such as Company Name and Order/Reference Number for Delivery; Contractor Name and Work Purpose for Temporary Workers).

### FR-09: Visitor Pre-Registration
- **FR-09.1:** Students and Faculty members **shall** be able to pre-register expected visitors up to 30 days in advance by filling in visitor name, phone number, relationship, visit date, expected arrival/departure time, and purpose of visit.
- **FR-09.2:** Upon submission, the system **shall** generate an alphanumeric unique Reference Code (e.g. `PR-984201`).
- **FR-09.3:** The system **shall** send an automated email confirmation to the host with the pre-registration reference details.

### FR-10: Manual Visitor Registration
- **FR-10.1:** If a visitor arrives without prior registration, the security guard **shall** manually register the visitor at the gate.
- **FR-10.2:** The manual registration form **shall** capture Visitor Name, Phone Number, Address, Government ID Type (Aadhaar, PAN, Driving License, Voter ID), Government ID Number, Purpose of Visit, Host College ID/Name, Department/Hostel, Vehicle Number (if applicable), and Gate Number.
- **FR-10.3:** The system **shall** support capturing a live visitor photograph via WebRTC camera snapshot on the walk-in registration form. To prevent unwanted camera hardware polling, intrusive permission prompts, or battery drain, the video stream **shall only activate upon explicit user initiation** via a "Start Camera" button (automatic device camera start on page load is strictly prohibited).

### FR-11: Visitor Verification & Blacklist Check
- **FR-11.1:** Before saving any new visitor entry, the system **shall** cross-check the visitor's Phone Number, Full Name, and Government ID Number against the `blacklisted_visitors` database table.
- **FR-11.2:** If a match is found on the blacklist, the system **shall** immediately display a prominent red security banner to the guard with the blacklist reason and block automatic access.

### FR-12: Entry Management & Logging
- **FR-12.1:** For every approved entry, the system **shall** automatically create an `access_logs` record containing Access ID, Person Type, Reference ID, Gate ID, Guard ID, Server Entry Date/Time, Verification Method, and Status (`INSIDE`).
- **FR-12.2:** The guard **shall NOT** be permitted to manually edit or backdate the server-generated entry timestamp.

### FR-13: Exit Management & Duration Calculation
- **FR-13.1:** The guard interface **shall** provide an active occupants list showing all individuals currently marked as `INSIDE`.
- **FR-13.2:** When a person exits, the guard **shall** locate the active record and click *"Record Exit"*.
- **FR-13.3:** The system **shall** record the server Exit Date/Time, Exit Gate ID, Exit Guard ID, update status to `EXITED`, and automatically compute the total duration spent inside the campus in minutes.
- **FR-13.4:** The system **shall** enforce a business rule ensuring Exit Time cannot precede Entry Time.

### FR-14: Notification System
- **FR-14.1:** The system **shall** generate automated email notifications via Flask-Mail/SMTP when a visitor is pre-registered, when a visitor checks in at the gate, and when security alerts are triggered.
- **FR-14.2:** The system **shall** store all outgoing notifications in the `notifications` database table for inbox display in Student and Faculty dashboards.

### FR-15: Visitor Search & Filtering
- **FR-15.1:** The guard and admin interfaces **shall** allow searching access logs and active occupants by Name, Phone Number, College ID, Reference Code, Gate, or Visitor Category.
- **FR-15.2:** Search queries **shall** return filtered results in less than 2 seconds using indexed database lookups.

### FR-16: Visitor History
- **FR-16.1:** Students and Faculty members **shall** be able to view a complete historical log of all visitors who have visited them, including entry time, exit time, gate, and visitor category.

### FR-17: Role-Specific Dashboards
- **FR-17.1 (Admin Dashboard):** **Shall** display total count metrics (Students, Faculty, Guards), Active Occupants Inside Campus counter, Today's Total Entries & Exits, Category Breakdown Charts, Pending Pre-Registrations, and Recent Security Events.
- **FR-17.2 (Guard Dashboard):** **Shall** prioritize instant College ID Verification bar, Pre-Registration Quick Search, Manual Registration trigger button, Active Occupants list, and Blacklist Alerts.
- **FR-17.3 (Student/Faculty Dashboard):** **Shall** display active profile summary, pre-registration form, request tracking status, visitor history, and notification inbox.

### FR-18: Reports Generation & Export
- **FR-18.1:** The Administrator **shall** be able to generate customized reports filtered by Date Range, Person Type (Student, Faculty, Visitor, Delivery, Worker), Department, Hostel, Gate, or Entry Status.
- **FR-18.2:** The system **shall** support exporting generated reports to formatted CSV files and printable HTML/PDF views.

### FR-19: Blacklist Management
- **FR-19.1:** The Administrator **shall** have authority to add individuals to the blacklist with full name, phone number, government ID number, reason for restriction, and active status.
- **FR-19.2:** The system **shall** log all blacklist additions and removals in the system audit log.

### FR-20: System Audit Logs
- **FR-20.1:** The system **shall** automatically log all security-sensitive events including User Login, Logout, Member Verifications, Visitor Registrations, Entry/Exit logs, Blacklist Edits, and Admin Configuration Changes.
- **FR-20.2:** Audit logs **shall** be read-only and immutable for all standard users.

### FR-21: Configurable Data Retention & Archiving Strategy
- **FR-21.1:** The system **shall** support a configurable retention period setting (default: 30 days, range: 7 to 365 days) managed by the Administrator.
- **FR-21.2:** The system **shall** provide an automated archival task (`archive_service.py`) that migrates completed `access_logs` records (status `EXITED`) older than the retention threshold into the `visitor_archive` table.
- **FR-21.3 (CRITICAL RULE):** The system **shall NEVER** archive, move, or delete any record where status is currently `INSIDE` or `PENDING`, regardless of how old the record is.

### FR-22: Security Guard Account Onboarding & ID Proof Verification
- **FR-22.1:** The Administrator **shall** be able to provision new Security Guard accounts directly via an onboarding modal (`#createGuardModal`).
- **FR-22.2:** The guard creation workflow **shall** collect Guard Badge ID / Username, Guard Full Name, Official Email, Phone Number, Assigned Gate (North Gate / South Gate), Password, **Guard Photograph** (`photo_file`), and **Guard ID Card / Proof Document** (`id_card_file`).
- **FR-22.3:** The system **shall** validate, securely store uploaded photo and ID card files (`static/uploads/photos/` and `static/uploads/id_cards/`), and link their file paths to `security_guards.photo_url` and `security_guards.id_card_proof_url`.
- **FR-22.4:** The Administrator user management console **shall** provide viewable ID Card Proof badges and modal previews for all roles (Students, Faculty, and Security Guards).

---

## 4. Non-Functional Requirements (NFR)

### 4.1 Performance Requirements
- **NFR-01 (Response Time):** College ID profile search queries must return complete results within 2.0 seconds under normal load.
- **NFR-02 (Dashboard Load):** Admin and Guard dashboards must render completely within 3.0 seconds.
- **NFR-03 (Concurrent Operations):** The backend server must support at least 100 simultaneous active guard and user connections without degradation.

### 4.2 Security Requirements
- **NFR-04 (Password Hashing):** All passwords stored using Werkzeug/Bcrypt salted hashes.
- **NFR-05 (Injection Prevention):** All database operations executed via SQLAlchemy ORM parameterized queries to prevent SQL injection.
- **NFR-06 (CSRF Protection):** All form submissions protected with Flask-WTF CSRF tokens.
- **NFR-07 (Session Security):** HTTP-only, SameSite session cookies enforced.

### 4.3 Reliability & Availability
- **NFR-08 (Uptime):** Target system availability of 99.5% during operational campus hours (06:00 to 23:00 IST).
- **NFR-09 (Data Integrity):** Foreign key constraints and transaction rollbacks configured to prevent orphan records.

### 4.4 Usability & Accessibility
- **NFR-10 (Touch & Mobile Friendly):** The Security Guard interface must feature large tap targets (minimum 44x44px buttons), high-contrast fonts, and minimal required typing for rapid gate operation.
- **NFR-11 (Responsive Layout):** UI must seamlessly scale across desktop monitors, laptops, Android tablets, and smartphones using Bootstrap 5 grid.

---

## 5. Business Rules

1. **Mandatory College ID Search:** Student and Faculty verification at gates must be initiated by entering the official College ID Number into the database search tool.
2. **Physical Photo Match:** Entry approval requires the security guard to visually confirm that the person present matches the photograph retrieved from the database.
3. **No Automatic Card Scanning Required:** Physical ID card scanning hardware is optional; database lookup is the primary V1 verification path.
4. **Server Timestamp Supremacy:** Entry and exit timestamps are generated exclusively by the server clock. Manual editing of timestamps by guards is prohibited.
5. **Exit Constraint:** A person's exit timestamp cannot be recorded prior to their entry timestamp.
6. **Active Occupant Retention Exemption:** Any individual currently marked as `INSIDE` campus is strictly immune from database archival or deletion.
7. **Blacklist Override:** A blacklisted visitor match automatically halts normal registration and requires explicit administrative clearance.
