# CampusShield - Smart Campus Visitor & Entry Portal

**Master of Computer Applications (MCA) Major Project**  
**School of Computer and Information Sciences (SCIS), University of Hyderabad**  
**Team Members (2):** Rishabh Omar (25MCMC27) & Lokesh Baraskar (25MCMC38)  

---

## 🛡️ Project Overview

**CampusShield** is an enterprise-grade campus security, access management, and visitor portal engineered specifically for higher education campus environments like the University of Hyderabad. The system streamlines security operations at physical campus gates, replaces manual register notebooks with database verification, tracks real-time campus visitors, and provides centralized administrative auditing and reports.

### Key Highlights:
- 🔍 **Check College ID (Student & Faculty Check):** Search by College ID Number -> Instant Database Lookup -> Photograph & Profile display -> Active/Inactive Status Check -> Displays *"Active Student – Entry Allowed"* or *"Inactive Student – Entry Denied"*. **Note:** Student and faculty campus entries are strictly zero-log (never saved in database entry logs).
- 🎟️ **Visitor Management (Pre-Registration & QR Passes):** Students & Faculty pre-register guests, generating unique reference codes (`PR-XXXXXX`) and dynamic QR Code Passes.
- 📷 **Camera QR Scanner & Passcode Verification:** Security Guards scan QR passes using device cameras or enter passcodes (`PR-XXXXXX`) for instant verification.
- 📝 **Manual Walk-In Check-In with On-Demand Live Camera:** Security guards register unannounced visitors and delivery personnel with server-timestamped entry/exit logs. Camera activation is explicitly guard-controlled via **"Start Camera"** to avoid unsolicited device polling on page load.
- 👮 **Comprehensive Guard Onboarding:** Administrators can provision Security Guards with Badge IDs, assigned gates, official contact info, **Guard Photographs**, and uploaded **Guard ID Card / Proof Documents** (`id_card_proof_url`) with full preview modals.
- 🚪 **Dual 24×7 Active Campus Gates:** Operating across North Gate and South Gate with automated shift assignment and multi-guard handovers.
- 📍 **Real-time Active Visitor Tracking:** Live counter and list of all visitors currently `INSIDE` campus vs `EXITED`, with automatically computed visit duration.
- 🚫 **Blacklist Security Warnings:** Real-time cross-referencing against blacklisted phone numbers, names, and Government IDs.
- 📦 **Configurable Data Archival Engine:** Automatically archives completed historical visitor logs older than retention period (default 30 days) while strictly preserving active `INSIDE` campus visitors.
- 📊 **Multi-Filter Analytical Reports:** Export daily, weekly, monthly, category, gate, and host-wise visitor logs to CSV.

---

## 🛠️ Tech Stack

- **Backend:** Python 3.10+, Flask 3.x, Flask-SQLAlchemy (ORM), Flask-Login, Flask-Mail, Werkzeug/Bcrypt
- **Database:** PostgreSQL (with SQLite fallback for instant local evaluation)
- **Frontend:** HTML5, Jinja2 Templates, Bootstrap 5, Custom CSS3 (Glassmorphic design, Dark/Light modes), Vanilla JS (Fetch AJAX, HTML5 QR Scanner API, WebRTC Camera Snapshot API)
- **Deployment:** Ubuntu Server, Nginx, Gunicorn, Systemd

---

## 📁 Repository & Project Structure

```
CampusShield/
├── app/
│   ├── models/           # SQLAlchemy Data Models (User, Member, Visitor, Log, Archive)
│   ├── routes/           # Blueprints (Auth, Admin, Guard, Student, Faculty, Reports, API)
│   ├── services/         # Business Logic (Access, Archival, Audit, Notifications)
│   ├── static/           # CSS (Glassmorphic design system), JS (Camera, Guard Search)
│   └── templates/        # Jinja2 HTML Views (Admin, Guard, Student, Faculty, Reports)
├── docs/                 # Complete Academic Documentation Suite
│   ├── 01_Software_Requirements_Specification.md
│   ├── 02_Feasibility_Study_Report.md
│   ├── 03_System_Architecture.md
│   ├── 04_Database_Design_and_ER_Diagram.md
│   ├── 05_Use_Case_Specifications.md
│   ├── 06_Data_Flow_Diagrams.md
│   ├── 07_Operational_Flowcharts.md
│   ├── 08_Test_Plan_and_Test_Cases.md
│   ├── 09_Deployment_Guide.md
│   └── 10_User_Guide.md
├── tests/                # Automated Unittest Suite
│   └── test_workflows.py
├── seed.py               # University of Hyderabad Sample Data Populator
├── config.py             # Flask App Settings
├── run.py                # Server Entrypoint
└── requirements.txt      # Dependencies
```

---

## 🚀 Quickstart Guide (Local Development Setup)

### 1. Prerequisites
Ensure Python 3.10+ is installed on your system.

### 2. Install Dependencies
```bash
cd CampusShield
python -m venv venv
# On Windows:
venv\Scripts\activate
# On Linux/Mac:
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Initialize & Seed Database
Run the seed script to create all tables and populate realistic University of Hyderabad test data:
```bash
python seed.py
```

### 4. Launch Application
```bash
python run.py
```
Open your browser and navigate to: **`http://127.0.0.1:5000`**

---

## 🔑 Demo Account Credentials

| Role | Username / College ID | Password | Portal Features |
|---|---|---|---|
| **ADMIN** | `admin` | `Admin@123` | System settings, Guard creation with ID proof, User approvals, Blacklist, Reports, Audit logs |
| **SECURITY GUARD** | `guard1` | `Guard@123` | North Gate (24×7), Check College ID (Student/Faculty), On-Demand Camera Walk-in Check-in, QR Scan & Entry/Exit Logging |
| **STUDENT (Active)** | `25MCMC27` | `Student@123` | SCIS Student Profile, Pre-register Visitors, View Dynamic QR Pass |
| **STUDENT (Active)** | `25MCMC38` | `Student@123` | SCIS Student Profile, Pre-register Visitors, View Dynamic QR Pass |
| **STUDENT (Pending/Inactive)** | `25MCMC99` (Vikram Singh) | `Student@123` | Inactive student test account (shows "Inactive Student – Entry Denied" at gate check) |
| **FACULTY (Active)** | `UOH-FAC-101` (Dr. K.V. Rao)| `Faculty@123` | SCIS Faculty Profile, Pre-register Guests, View Dynamic QR Pass |

---

## 👥 Team Members

This project is developed by **2 Team Members**:
1. **Rishabh Omar (`25MCMC27`)** — Frontend UI/UX, Gate Operations, WebRTC Live Camera Integration & Black-Box Testing
2. **Lokesh Baraskar (`25MCMC38`)** — Database Architecture, Backend Services, RBAC Security & White-Box Automated Testing

---

## 🧪 Run Automated Tests
```bash
python -m unittest discover tests
```
*Result:* **32/32 Tests Passed (100% OK)** across authentication, zero-log privacy, on-demand camera walk-in check-in, guard ID card proof uploads, passcode exit search, duplicate pass prevention, and multi-gate handovers.
