# Test Plan & Test Cases Matrix
## CampusShield - Smart Campus Visitor & Entry Portal

**Course:** Master of Computer Applications (MCA) Major Project  
**Department:** School of Computer and Information Sciences (SCIS)  
**Organisation:** University of Hyderabad  
**Authors:** Rishabh Omar (25MCMC27) & Lokesh Baraskar (25MCMC38)  
**Project Guide & Supervisor:** Dr. Naveen Nekuri Sir  
**Document Version:** 2.0 (Post-Execution & Regression Verified)  
**Date:** November 2026  

---

## 1. Test Strategy Overview

The testing methodology for CampusShield incorporates Unit Testing, Integration Testing, Functional Verification, Security Auditing, Performance Load Verification, and End-to-End User Acceptance Testing (UAT).

CampusShield automates and modernizes manual gate registers with digital visitor pre-registration, dynamic QR code passes, live WebRTC camera capture for walk-ins, strict blacklist matching, multi-guard shared shift coordination, zero-log member identity verification, tamper-resistant access records, automated audit trails, and privacy-preserving data archival.

---

## 2. Comprehensive Test Cases Matrix (31 Automated Test Suites)

| Test ID | Test Method / Focus Area | Test Description & Inputs | Expected Outcome | Execution Status |
|---|---|---|---|:---:|
| **TC-01** | `test_student_registration_validation_rules` | Validates regex formats on College ID (`25MCMC27`), department, degree program, and email | Form validates format; creates account with `PENDING` status | **PASS** |
| **TC-02** | `test_admin_rejection_storage_and_reevaluation` | Admin rejects registration with mandatory reason text | Rejection reason saved, user blocked from login with reason banner, Admin can re-evaluate | **PASS** |
| **TC-03** | `test_student_and_faculty_gate_check_no_logs` | Guard searches active/inactive Student & Faculty College IDs | Displays photo and status; strictly inserts **0 records** in `AccessLog` (Zero-Log Privacy) | **PASS** |
| **TC-04** | `test_full_profile_registration_and_admin_details` | Registration captures full profile (hostel, room, batch, contact); Admin opens user modal | Full profile persisted; modal renders all attributes including photo and ID proof | **PASS** |
| **TC-05** | `test_prereg_past_date_rejection_and_auto_cancellation` | Pre-registration with yesterday's date vs today/future date | Past date rejected with validation error; existing past passes auto-cancelled | **PASS** |
| **TC-06** | `test_registration_phone_strict_digits_and_no_duplicates` | Submits 9-digit, 11-digit, non-numeric, or duplicate phone numbers | Strict 10-digit validation enforced; duplicate phone registration rejected | **PASS** |
| **TC-07** | `test_user_delete_pre_registration` | Host deletes unvisited, unverified pre-registration pass | Pass safely removed from database; cannot be deleted if already checked in | **PASS** |
| **TC-08** | `test_visitor_phone_compulsory_and_strict_digits` | Pre-reg and walk-in forms submitted with blank or invalid visitor phone | Compulsory 10-digit visitor phone enforced across forms | **PASS** |
| **TC-09** | `test_guard_verify_member_light_contrast` | Renders member verification screen under high outdoor daylight simulation | High-contrast WCAG-compliant styling, bold badges, and large touch targets verified | **PASS** |
| **TC-10** | `test_notifications_drawer_right_bell_icon` | Student & Faculty navbar notification bell and offcanvas slide drawer | Bell displays unread badge; drawer lists alerts, arrival notices, and pre-reg confirmations | **PASS** |
| **TC-11** | `test_guard_walkin_live_camera_only_multi_photo` | Walk-in registration with compulsory live WebRTC person photo, optional vehicle & extra photos | Rejects raw file gallery upload; enforces camera base64 stream; saves multiple photos | **PASS** |
| **TC-12** | `test_lan_http_redirects_to_https_mirror_for_camera` | LAN client connects via HTTP (`http://<LAN_IP>:5000`) | Automatically redirected to HTTPS mirror (`https://<LAN_IP>:5443`) for WebRTC camera access | **PASS** |
| **TC-13** | `test_guard_walkin_host_id_validation_and_uppercase_ids` | Guard enters walk-in host ID in lowercase (e.g. `25mcmc27`) | System normalizes to uppercase, validates host presence, and links host user ID | **PASS** |
| **TC-14** | `test_guard_shared_entry_exit_records_across_guards` | Guard 1 records visitor entry at South Gate; Guard 2 records exit at North Gate | Shared live occupancy list reflects entry; Guard 2 records exit with precise gate attribution | **PASS** |
| **TC-15** | `test_uoh_only_two_24x7_gates_south_and_north` | Seed and startup checks query campus physical security gates | Strictly 2 active gates configured: `South Gate (24×7 Open)` and `North Gate (24×7 Open)` | **PASS** |
| **TC-16** | `test_entry_logs_display_host_for_prereg_and_walkin_with_host` | Query `/guard/entry-logs` for pre-registered visitor and walk-in with host | Table displays host name, ID, and department badge for both visitor types | **PASS** |
| **TC-17** | `test_guard_dashboard_minimal_and_visitor_row_detail_view` | Guard dashboard rendering and visitor row click modal | Clean, un-duplicated cards render; clicking any visitor row opens modal with live photos | **PASS** |
| **TC-18** | `test_admin_portal_dashboard_audit_toggles_and_master_data` | Admin dashboard metrics, audit log filtering, and master data management | Dashboard counters accurate; departments, hostels, and gates editable with full audit logging | **PASS** |
| **TC-19** | `test_admin_visitor_records_read_only_and_dashboard_redirect` | Admin attempts to access guard operational check-in/out endpoints | Admin blocked from operational gate check-in/exit; redirected to administrative view | **PASS** |
| **TC-20** | `test_admin_search_user_by_college_id` | Admin searches user accounts by College ID / Username | Instant query returns target student/faculty/guard profile and status | **PASS** |
| **TC-21** | `test_guard_verify_member_shows_full_user_details` | Guard queries Student (`25MCMC27`) or Faculty (`UOH-FAC-101`) | Modal displays full profile: Name, Dept, Degree/Desig, Hostel, Room, Phone, and Photo | **PASS** |
| **TC-22** | `test_preregistration_valid_id_optional_and_guard_view_person_not_added_or_none` | Host submits pre-registration omitting optional Govt ID | Pass successfully created; Guard view gracefully displays *"Person not added or none"* | **PASS** |
| **TC-23** | `test_preregistration_edit_allowed_before_verification_and_locked_after_entry` | Host edits visitor name before vs after guard gate check-in | Edit allowed when `APPROVED`; edit strictly locked and blocked once `CHECKED_IN` | **PASS** |
| **TC-24** | `test_walkin_visitor_guard_filled_details_viewable_by_host_user_on_dashboard_row_click` | Host clicks walk-in visitor in dashboard history table | Modal opens displaying guard-captured photo, vehicle number, arrival gate, and purpose | **PASS** |
| **TC-25** | `test_registration_direct_to_admin_approval_without_otp` | Direct student registration workflow | Validated registration goes directly to Admin approval queue with `PENDING` state | **PASS** |
| **TC-26** | `test_forgot_password_email_otp_and_reset_flow` | User requests password reset via College ID/Email -> submits OTP + new password | 6-digit OTP emailed, verified, password updated, session invalidated, audit recorded | **PASS** |
| **TC-27** | `test_student_pre_registration_allowed_categories_only` | Student attempts to pre-register Official Guest vs Family/Friend | Only student-permitted categories selectable; unauthorized categories rejected | **PASS** |
| **TC-28** | `test_faculty_pre_registration_category_restrictions` | Faculty pre-registers Academic Guest, Official Visitor, Vendor | Faculty-permitted categories allowed; enforces category business rules | **PASS** |
| **TC-29** | `test_admin_delete_user_account_permanently_and_safely` | Admin deletes user account permanently | Safely cascades/disassociates related records, maintains audit log, removes user from DB | **PASS** |
| **TC-30** | `test_admin_update_user_details_and_profile` | Admin modifies user email, phone, room number, or guard ID proof URL | Updates validated, committed to DB, and reflected in user tables immediately | **PASS** |
| **TC-31** | `test_user_cannot_update_photo_only_admin_can_change` | Standard Student/Faculty attempts to update profile photo via form | User profile photo change restricted; only Admin possesses authority to update official photos | **PASS** |

---

## 3. Automated Test Execution Results

```text
----------------------------------------------------------------------
Ran 31 tests in 83.101s

OK
```

- **Total Test Cases Executed:** 31
- **Passed:** 31 (100%)
- **Failed:** 0 (0%)
- **Errors:** 0 (0%)
- **Regression Verification:** Complete system health verified across all 4 user roles, database relational constraints, camera feeds, and multi-gate handovers.
