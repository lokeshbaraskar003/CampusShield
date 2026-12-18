# Operational Flowcharts
## CampusShield - Smart Campus Visitor & Entry Portal

**Course:** Master of Computer Applications (MCA) Major Project  
**Department:** School of Computer and Information Sciences (SCIS)  
**Organisation:** University of Hyderabad  
**Authors:** Rishabh Omar (25MCMC27) & Lokesh Baraskar (25MCMC38)  
**Project Guide & Supervisor:** Dr. Naveen Nekuri Sir  
**Document Version:** 2.0 (Post-Execution & Verified)  
**Date:** November 2026  

---

## 1. Student / Faculty College ID Gate Verification Flowchart

```mermaid
flowchart TD
    Start([Member Arrives at Gate]) --> InputID[Guard Asks for College ID Number]
    InputID --> SearchDB[Guard Types College ID & Searches DB]
    SearchDB --> QueryDB{College ID Exists in DB?}
    
    QueryDB -- No --> AlertNotFound[Display Red Alert: 'College ID Not Found']
    AlertNotFound --> Deny1[Deny Entry / Redirect to Manual Reg] --> End([Stop])
    
    QueryDB -- Yes --> CheckActive{Account Active?}
    CheckActive -- No --> AlertInactive[Display Red Alert: 'Account Inactive']
    AlertInactive --> Deny2[Deny Entry & Log Security Event] --> End
    
    CheckActive -- Yes --> FetchProfile[Retrieve Full Profile & Photograph]
    FetchProfile --> DisplayModal[Display Photo & Profile Details on Guard Screen]
    DisplayModal --> VisualCheck[Guard Visually Compares Displayed Photo with Person]
    VisualCheck --> MatchDecision{Photograph Matches Person?}
    
    MatchDecision -- No --> DenyMismatch[Guard Clicks 'Deny - Photo Mismatch']
    DenyMismatch --> LogMismatch[Log Photo Mismatch Event in Audit Log] --> End
    
    MatchDecision -- Yes --> DisplayStatus[System Displays: 'Active Student – Entry Allowed' or 'Active Faculty – Entry Allowed']
    DisplayStatus --> ZeroLogNotice[DATABASE POLICY: 0 Entry/Exit Transaction Logs Saved in DB] --> End([Entry Verification Complete])
```

---

## 2. Visitor Pre-Registration & Gate Check-in Flowchart

```mermaid
flowchart TD
    StartPre([Host Member Logs in to Portal]) --> PreRegForm[Host Fills Visitor Pre-Registration Form]
    PreRegForm --> SubmitPre[Host Submits Request]
    SubmitPre --> GenCode[System Generates Unique Code PR-XXXXXX]
    GenCode --> SavePre[Save Pre-Registration as APPROVED]
    SavePre --> SendEmail[Send Confirmation Email to Host & Visitor]
    SendEmail --> VisitorArrival([Visitor Arrives at Campus Gate])
    
    VisitorArrival --> GiveCode[Visitor Gives Name / Reference Code PR-XXXXXX]
    GiveCode --> GuardSearch[Guard Searches Reference Code in Gate Interface]
    GuardSearch --> CodeValid{Valid Active Pre-Registration Found?}
    
    CodeValid -- No --> ManualFallback[Switch to Manual Visitor Registration]
    
    CodeValid -- Yes --> DisplayPreDetails[Display Pre-Registered Visitor Details & Host Info]
    DisplayPreDetails --> VerifyGovtID[Guard Checks Physical Govt ID]
    VerifyGovtID --> ApprovePre[Guard Clicks 'Approve Pre-Reg Entry']
    ApprovePre --> SaveLog[Save Access Log as INSIDE with Server Timestamp]
    SaveLog --> NotifyArrival[Send Arrival Email Alert to Host Member] --> End([Entry Complete])
```

---

## 3. Data Archival & Retention Workflow Flowchart

```mermaid
flowchart TD
    StartArch([Data Archival Process Triggered]) --> ReadSettings[Read System Setting: retention_period_days]
    ReadSettings --> QueryCandidates[Query Access Logs WHERE status = 'EXITED' AND exit_time < NOW - retention_days]
    QueryCandidates --> CheckCount{Any Eligible Completed Records?}
    
    CheckCount -- No --> LogNoAction[Log: 'No Records Eligible for Archival'] --> EndArch([Stop])
    
    CheckCount -- Yes --> LoopRecords[Iterate Candidates]
    LoopRecords --> SafetyCheck{Is Status Equal to 'INSIDE'?}
    
    SafetyCheck -- Yes --> SkipRecord[STRICT SAFETY EXEMPTION: Skip Record] --> NextRecord
    
    SafetyCheck -- No --> CopyToArchive[Copy Log Record to visitor_archive Table]
    CopyToArchive --> DeletePrimary[Delete Record from Primary access_logs Table]
    DeletePrimary --> NextRecord{More Records?}
    
    NextRecord -- Yes --> LoopRecords
    NextRecord -- No --> AuditArchival[Record Archival Action in audit_logs Table] --> EndArch
```

---

## 4. Manual Walk-in Check-in with On-Demand Live Camera Capture

```mermaid
flowchart TD
    StartWalk([Unannounced Visitor Arrives at Gate]) --> OpenForm[Guard Navigates to /guard/register-visitor]
    OpenForm --> CamIdle[Camera Hardware Stays Inactive - No Unprompted Polling]
    CamIdle --> FillDetails[Guard Enters Visitor Name, Phone, Govt ID, Host & Gate]
    FillDetails --> ClickStartCam[Guard Clicks 'Start Camera' Button]
    ClickStartCam --> RequestStream[getUserMedia Requests WebRTC Video Stream]
    RequestStream --> CamFeedLive[Live Video Stream Displays in Viewport]
    CamFeedLive --> ClickSnap[Guard Clicks 'Capture Photo']
    ClickSnap --> RenderCanvas[Video Frame Painted to Canvas & Converted to Base64 JPEG]
    RenderCanvas --> PreviewThumb[Thumbnail Preview Rendered & Injected into Hidden Input]
    PreviewThumb --> StopStream[Media Stream Tracks Stopped / Camera Powered Down]
    StopStream --> SubmitEntry[Guard Clicks 'Submit & Record Entry']
    SubmitEntry --> BlacklistScan{Matched in Blacklist DB?}
    
    BlacklistScan -- Yes --> RedAlert[Flash Red Security Banner: DO NOT ENTER] --> EndDenied([Entry Denied])
    BlacklistScan -- No --> SaveAccessLog[Create AccessLog with Status INSIDE]
    SaveAccessLog --> SuccessNotice[Flash Green Approval: Entry Granted] --> EndAllowed([Entry Logged])
```

---

## 5. Administrator Security Guard Onboarding Flowchart (with Photo & ID Proof Upload)

```mermaid
flowchart TD
    AdminStart([Admin Opens /admin/users]) --> ClickAddGuard[Admin Clicks '+ Add Security Guard']
    ClickAddGuard --> OpenModal[Display #createGuardModal with Form Fields]
    OpenModal --> FillGuardData[Enter Badge ID, Full Name, Email, Phone, Assigned Gate & Password]
    FillGuardData --> SelectPhoto[Select Guard Photograph File - JPG/PNG/WEBP]
    SelectPhoto --> SelectIDProof[Select Official ID Card Proof Document - PDF/JPG/PNG]
    SelectIDProof --> SubmitGuardForm[Admin Clicks 'Create Guard Account']
    SubmitGuardForm --> ValidateData{Files Valid & Unique Username/Badge?}
    
    ValidateData -- No --> ShowErr[Show Error: Duplicate Badge or Unsupported Format] --> EndError([Fix Form Inputs])
    
    ValidateData -- Yes --> SaveFiles[Save Photo to static/uploads/photos/ & ID to static/uploads/id_cards/]
    SaveFiles --> HashPass[Hash Password with Werkzeug/Bcrypt]
    HashPass --> CreateRecords[Insert into users & security_guards with id_card_proof_url]
    CreateRecords --> AuditLog[Write Action CREATE_USER to audit_logs Table]
    AuditLog --> RefreshTable[User Table Renders Guard with Photo & 'ID Proof' View Modal] --> EndSuccess([Guard Active & Ready for Duty])
```
