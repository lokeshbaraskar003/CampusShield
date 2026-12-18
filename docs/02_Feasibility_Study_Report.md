# Feasibility Study Report
## CampusShield - Smart Campus Visitor & Entry Portal

**Course:** Master of Computer Applications (MCA) Major Project  
**Department:** School of Computer and Information Sciences (SCIS)  
**Organisation:** University of Hyderabad  
**Authors:** Rishabh Omar (25MCMC27) & Lokesh Baraskar (25MCMC38)  
**Project Guide & Supervisor:** Dr. Naveen Nekuri Sir  
**Document Version:** 2.0 (Post-Execution & Verified)  
**Date:** November 2026  

---

## Executive Summary

This Feasibility Study Report evaluates the technical, operational, financial, organizational, schedule, infrastructure, security, and risk parameters regarding the deployment of **CampusShield: Smart Campus Visitor & Entry Portal** across the University of Hyderabad (UoH) campus.

### Core Question Answered:
> **"Can CampusShield realistically be developed, deployed, and operationalized within the University of Hyderabad campus environment?"**

**Conclusion:** **YES.** The evaluation confirms that CampusShield is technically achievable, economically viable, operationally practical, and highly beneficial for institutional security.

---

## 1. Technical Feasibility

### 1.1 Technology Stack Assessment
The selected tech stack — **Python 3, Flask, SQLAlchemy, PostgreSQL, Bootstrap 5, Vanilla JS** — is ideally suited for university-scale deployment:
- **Flask Backend:** Lightweight, battle-tested, modular, and easy to maintain by student developers and IT staff.
- **PostgreSQL Database:** Industrial-grade relational DB capable of executing complex queries, high concurrency, indexing, and automatic partitioning.
- **Bootstrap 5 & Vanilla JS:** Cross-platform web interface compatible with existing gate computers, tablets, and mobile devices without requiring specialized client app installation.

### 1.2 Hardware & System Constraints
- **Gate Terminals:** Any standard desktop PC, laptop, or Android/iOS tablet with Google Chrome or Firefox can operate CampusShield. No specialized proprietary hardware is required.
- **Server Infrastructure:** A single 4-Core CPU, 16GB RAM Linux VM running Ubuntu 22.04 LTS can easily process all daily access logging for 5,000+ daily visitors and 10,000+ university members.

---

## 2. Economic & Financial Feasibility

### 2.1 Cost Breakdown

| Item Category | Component Description | Estimated Initial Cost (INR) | Recurring Annual Cost (INR) |
|---|---|---|---|
| **Software Licensing** | Open-source Stack (Python, Flask, PostgreSQL, Nginx) | ₹0 (Open Source) | ₹0 |
| **Server Hardware** | On-Premise University Linux Server / VM allocation | ₹0 (Utilizes UoH IT Infrastructure) | ₹0 |
| **Gate Devices** | 4 Desktop PCs / Android Tablets at Gates | ₹60,000 (if new) / ₹0 (reused) | ₹5,000 (maintenance) |
| **Development** | In-house MCA Project | ₹0 | ₹0 |
| **Network & Hosting** | Existing Campus Wi-Fi / LAN Network | ₹0 | ₹0 |
| **Total Estimated Budget** | **Initial Setup Cost** | **₹60,000 (Max)** | **₹5,000 / Year** |

### 2.2 Financial Viability Analysis
Replacing paper logbooks across 4 campus gates saves approximately ₹25,000 annually in register books, printing, and administrative log storage costs. Furthermore, the efficiency gains in security guard response times and loss prevention far outweigh the nominal setup cost.

---

## 3. Operational Feasibility

### 3.1 Security Guard Usability
- The Security Guard UI is optimized specifically for rapid physical gate management.
- **Workflow Efficiency:** Searching a student's College ID takes less than 5 seconds (typing 8 characters -> instant photo display -> single click approval).
- **Minimal Technical Skills Required:** Guards only need basic web browsing familiarity. Large touch-friendly buttons and visual indicators ensure smooth adoption.

### 3.2 Student & Faculty Adoption
- Self-service visitor pre-registration allows students and faculty to register guests from their smartphones or laptops before arrival, eliminating gate waiting times.

---

## 4. Infrastructure Feasibility

### 4.1 Campus Network Infrastructure
- University of Hyderabad possesses a robust optical fiber backbone and campus-wide Wi-Fi network. Gate security booths at Gate 1 and South Gate are connected to the main network.
- **Bandwidth Requirement:** Lightweight HTTP payload (< 50 KB per request) ensures smooth operation even under low-bandwidth network conditions.

---

## 5. Schedule & Project Feasibility

### 5.1 Project Milestone Schedule

```
Week 1 - 2: Requirements Analysis, SRS & Feasibility Confirmation
Week 3 - 4: Database Schema Design & Flask Architecture Setup
Week 5 - 6: Authentication, Member Lookup & Guard Verification Module
Week 7 - 8: Visitor Pre-Registration, Manual Check-in & Exit Workflows
Week 9 - 10: Reports, Audit Logging & Archival Engine Integration
Week 11 - 12: Testing, Security Auditing & Pilot Deployment at Gate 1
```

---

## 6. Security, Privacy & Compliance Feasibility

### 6.1 Data Privacy & Institutional Protection
- All personal data (student records, visitor phone numbers, government ID numbers) are stored securely within the internal university database.
- Role-based access ensures security guards can only view necessary visitor/member fields during active verification.
- Audit logs track all data access and administrative updates.

---

## 7. Organizational Feasibility & Stakeholder Approval

- **Primary Stakeholders:** Chief Security Officer, Chief Administrative Officer, Deans, Hostel Wardens, Students, Security Staff.
- **Institutional Alignment:** Aligns directly with University of Hyderabad's digital transformation policy and smart campus safety directives.

---

## 8. Risk Assessment & Risk Mitigation Matrix

| Risk Factor | Risk Level | Potential Impact | Mitigation Strategy |
|---|---|---|---|
| **Network Outage at Gates** | Medium | Temporary inability to query backend DB | Implement local caching & emergency offline mode fallback |
| **Incorrect College ID Input** | Low | Access delay or photo miss | Auto-suggest / autocomplete on digits with immediate clear button |
| **Security Guard Resistance** | Medium | Slow adoption at gates | Conduct 1-hour hands-on training sessions with visual quick-reference guides |
| **High Database Growth** | Medium | Query slowdown over months | Enforce automated 30-day archival engine for completed `EXITED` logs |

---

## Final Recommendation & Phased Rollout Plan

### Strategic Phased Implementation Roadmap:

```
[ PHASE 1: DEVELOPMENT & INTERNAL TESTING ]
                    │
                    ▼
[ PHASE 2: PILOT DEPLOYMENT AT MAIN GATE (GATE 1) ]
  - Run CampusShield alongside paper registers for 1 week
  - Train 6 Security Guards across 3 shifts
                    │
                    ▼
[ PHASE 3: EVALUATION & STAKEHOLDER FEEDBACK ]
  - Measure gate throughput & review guard logs
                    │
                    ▼
[ PHASE 4: CAMPUS-WIDE ROLLOUT ]
  - Expand to South Gate, East Gate & Hostel Complex Entry Gates
```

**Final Decision:** Proceed with Phase 1 Development immediately.
