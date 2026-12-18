# Data Flow Diagrams (DFD)
## CampusShield - Smart Campus Visitor & Entry Portal

**Course:** Master of Computer Applications (MCA) | **Organisation:** University of Hyderabad  

---

## 1. Context Diagram (Level 0 DFD)

The Context Diagram illustrates the global system boundaries of CampusShield and its data exchanges with external entities (Administrator, Security Guard, Student, Faculty, Visitor, SMTP Server).

```
                      +-------------------+
                      |   Administrator   |
                      +---------+---------+
                                | System Config, Blacklist, User Approvals
                                v
+------------------+  Member Lookups   +-------------------------+  Email Alerts  +---------------+
|  Security Guard  |------------------>|                         |--------------->|  SMTP Server  |
|  (At Gate)       |<------------------|       CampusShield      |                +---------------+
+------------------+  Photo & Status   |       System 0.0        |
                                       |                         |<---------------
+------------------+  Pre-Registrations|                         | Host Details
| Student / Faculty|------------------>|                         |
+------------------+                   +-------------------------+
```

---

## 2. Level 1 Data Flow Diagram (Overall System Operations)

```mermaid
graph TD
    %% External Entities
    Guard[Security Guard]
    Member[Student / Faculty]
    Admin[Administrator]
    SMTPServer[SMTP Mail Server]

    %% Processes
    P1[1.0 Authentication & User Approval]
    P2[2.0 Student/Faculty ID Verification]
    P3[3.0 Visitor Pre-Reg & Manual Reg]
    P4[4.0 Entry & Exit Logging Engine]
    P5[5.0 Reports & Audit Logging]
    P6[6.0 Data Archival & Retention Worker]

    %% Data Stores
    D1[(D1: Users & Profiles)]
    D2[(D2: Pre-Registrations)]
    D3[(D3: Access Logs)]
    D4[(D4: Blacklist)]
    D5[(D5: Visitor Archive)]
    D6[(D6: Audit Logs)]

    %% Data Flows
    Admin -->|User Approval/Deactivate| P1
    P1 -->|Read/Write| D1
    Member -->|Pre-Reg Form| P3
    P3 -->|Validate Duplicate & Write| D2
    P3 -->|Trigger Email| SMTPServer

    Guard -->|College ID Search| P2
    P2 -->|Lookup Profile| D1
    P2 -->|Display Photo & Active Status| Guard
    Note over P2, D3: Privacy Policy: 0 AccessLog entries saved for Student/Faculty

    Guard -->|Manual Visitor Data| P3
    P3 -->|Check Blacklist| D4
    P3 -->|Write Log INSIDE| D3

    Guard -->|Record Exit| P4
    P4 -->|Update Status EXITED| D3

    Admin -->|Generate Reports| P5
    P5 -->|Query Logs| D3
    P5 -->|Write Audit Event| D6

    P6 -->|Query EXITED > 30 Days| D3
    P6 -->|Move Historical Records| D5
    Note over P6: Active INSIDE Occupants Exempted from Archival
```

---

## 3. Level 2 Data Flow Diagrams (Detailed Process Breakdowns)

### 3.1 Level 2 DFD (Process 2.0: Member Gate Verification & Privacy Policy)
```
[Security Guard] ────(College ID Number)────► [2.1 Query Student/Faculty Store D1]
                                                        │
                                                        ▼
                                            [2.2 Fetch Profile & Photo Path]
                                                        │
                                                        ▼
                                            [2.3 Render Profile Modal on Guard Screen]
                                                        │
                                            [Physical Visual Comparison]
                                                        │
                                        ┌───────────────┴───────────────┐
                                        ▼                               ▼
                             (Matches Photo & Active)        (No Match or Inactive)
                                        │                               │
                            [2.4 Display Green Banner]      [2.5 Display Red Banner]
                            "Active Student - Entry Allowed" "Inactive Student - Entry Denied"
                                        │                               │
                                        ▼                               ▼
                            [PRIVACY COMPLIANCE NOTICE]     [Write Audit Log D6]
                            (0 AccessLog entries saved)
```

---

### 3.2 Level 2 DFD (Process 3.0: Visitor Pre-Registration & Gate Check-in)
```
[Host Student/Faculty] ────(Visitor Form Data)────► [3.1 Form Validation & Submit Lock]
                                                            │
                                                            ▼
                                                [3.2 Duplicate Pass Pre-Check]
                                                            │
                                                            ├─► Reads [D2: Pre-Registrations]
                                                            │
                                        ┌───────────────────┴───────────────────┐
                                        ▼                                       ▼
                         (Duplicate Active Pass Found)            (Pass Unique & Valid)
                                        │                                       │
                         [3.3 Return Flash Warning]              [3.4 Insert DB Record & Code]
                                        │                                       │
                                        ▼                                       ▼
                            [Display Warning]                   [D2: Pre-Registrations]
                                                                                │
                                                                                ▼
                                                                [3.5 Generate QR Pass & Code]
                                                                                │
                                                                                ▼
                                                                [Guard Scans QR Code at Gate]
                                                                                │
                                                                                ▼
                                                                [3.6 Cross-check Blacklist D4]
                                                                                │
                                                                                ▼
                                                                [Write AccessLog D3 (INSIDE)]
```

---

### 3.3 Level 2 DFD (Process 4.0: Manual Walk-in Check-in & WebRTC Capture)
```
[Security Guard] ────(Visitor Inputs & WebRTC Photo)────► [4.1 Form & Camera Capture]
                                                                    │
                                                                    ▼
                                                        [4.2 Cross-check Security Blacklist D4]
                                                                    │
                                                ┌───────────────────┴───────────────────┐
                                                ▼                                       ▼
                                   (Blacklist Match Found)                   (Visitor Clean)
                                                │                                       │
                                    [4.3 Block Entry & Alert]                [4.4 Write Visitor Master D10]
                                    "VISITOR BLACKLISTED"                               │
                                                │                                       ▼
                                                ▼                            [4.5 Write AccessLog D3]
                                     [Write Security Audit D6]               (Status INSIDE, Server Time)
```

---

### 3.4 Level 2 DFD (Process 6.0: Data Archival & Safety Exemption Worker)
```
[Background Archival Trigger] ────► [6.1 Read Retention Period Setting (D6)]
                                                │
                                                ▼
                                    [6.2 Query Candidate Access Logs (D3)]
                                    (WHERE status = 'EXITED' AND exit_time < NOW - 30 days)
                                                │
                                                ▼
                                    [6.3 Iterate Records & Check Safety Rule]
                                                │
                                ┌───────────────┴───────────────┐
                                ▼                               ▼
                     (Status == 'INSIDE')             (Status == 'EXITED')
                                │                               │
                     [STRICT SAFETY EXEMPTION]        [6.4 Copy Record to Archive (D5)]
                     (Do Not Touch Record)                      │
                                                                ▼
                                                      [6.5 Delete from Live DB (D3)]
                                                                │
                                                                ▼
                                                      [6.6 Write Audit Event (D6)]
```
