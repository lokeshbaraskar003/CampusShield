# User Manual & Operational Guide
## CampusShield - Smart Campus Visitor & Entry Portal

**Course:** Master of Computer Applications (MCA) Major Project  
**Department:** School of Computer and Information Sciences (SCIS)  
**Organisation:** University of Hyderabad  
**Authors:** Rishabh Omar (25MCMC27) & Lokesh Baraskar (25MCMC38)  
**Project Guide & Supervisor:** Dr. Naveen Nekuri Sir  
**Document Version:** 2.0 (Post-Execution & Verified)  
**Date:** November 2026  

---

## 1. Public Portal & Authentication

### 1.1 Secure Portal Sign-In
1. Navigate to `http://127.0.0.1:5000` (or `https://<LAN_IP>:5443` on Wi-Fi).
2. Enter your unique **College ID / Employee ID / Badge ID** (e.g. `25MCMC27`, `UOH-FAC-101`, `guard1`, `admin`) and Password.
3. Click **Sign In to Portal**.
4. **Demo Quick Login Shortcuts:** For demonstration and development convenience, single-click role cards (**Administrator**, **Security Guard**, **Student**, **Faculty Member**) are situated directly below the "Register Here" link. Clicking any card auto-fills demo credentials and logs in immediately.
5. **Help & Support:** If any user encounters difficulties, official support contacts are permanently consolidated in the portal footer:
   - 📞 Emergency Control Room: `+91 40 2313 2100`
   - ✉️ Admin Helpline: `campusshield7@gmail.com`

---

## 2. Security Guard Operational Manual (Gate Control)

### 2.1 Verifying Student & Faculty Members ("Check College ID")
1. Security Guard navigates to **Verify College ID** (`/guard/verify-member`).
2. Enter Student or Faculty College ID / Employee ID (e.g. `25MCMC27` or `UOH-FAC-101`).
3. System matches database record and checks Active/Inactive status.
4. **Active Student** -> Displays: *"Active Student – Entry Allowed"* (Green Banner) with profile photo, department, and hostel.
5. **Inactive Student** -> Displays: *"Inactive Student – Entry Denied"* (Red Banner).
6. **Active Faculty** -> Displays: *"Active Faculty – Entry Allowed"* (Green Banner) with profile photo, designation, and department.
7. **Inactive Faculty** -> Displays: *"Inactive Faculty – Entry Denied"* (Red Banner).
8. **Institutional Privacy Policy:** The system strictly inserts **0 records** in `AccessLog`. Member routine campus movements are never saved to database entry/exit logbooks.

---

### 2.2 Processing Pre-Registered Visitors (QR Pass & Reference Code)
1. If a visitor presents a dynamic QR Pass or Reference Code (e.g. `PR-849201`), click **Scan / Verify Visitor** (`/guard/verify-visitor`).
2. Scan the QR code using the device camera (`html5-qrcode`) or type the 6-character code into the search field.
3. System fetches pre-registration details, visitor name, contact, destination, and host member information.
4. Verify the visitor's government ID against the displayed record.
5. Click **Check-In Visitor**. The pass status transitions to `CHECKED_IN`, the visitor is marked `INSIDE`, and the host member receives an instant email and dashboard notification.

---

### 2.3 Manual Walk-In Registration with On-Demand Live Camera
1. If an unannounced visitor or delivery driver arrives, click **Walk-in Check-in** (`/guard/register-visitor`).
2. Fill in Visitor Name, Phone Number, Govt ID Type/Number, Host College ID/Name, Department/Hostel, Vehicle Number, and Purpose.
3. **On-Demand Camera Activation:**
   - The camera remains offline and inactive by default when the page opens (avoiding unprompted browser permission alerts or battery drain).
   - Click **Start Camera** to initialize the webcam video feed.
   - Position the visitor in front of the lens.
   - Click **Capture Photo** to take a live photo. The captured frame is previewed as a thumbnail and encoded for submission.
   - Click **Stop Camera** (or let the form handle stream termination automatically upon submission).
4. Click **Submit & Record Entry**.
5. *Security Blacklist Notice:* If the visitor's phone, name, or government ID matches an active entry in the blacklist, access is immediately blocked with a prominent red security warning banner.

---

### 2.4 Recording Campus Exits & Calculating Visit Duration
1. When a visitor departs, open **Active Inside** (`/guard/active-inside`).
2. Locate the visitor row using the real-time search box or filter bar (`All`, `Still Inside`, `Exited`).
3. Click **Record Exit**.
4. The system updates status to `EXITED`, logs the exit gate and guard, and automatically computes total visit duration in minutes.

---

## 3. Student & Faculty User Guide

### 3.1 Pre-Registering an Expected Visitor
1. Log in to the portal (`25MCMC27` or `UOH-FAC-101`).
2. Click **Pre-Register Visitor**.
3. Fill in Visitor Name, Phone Number, Relationship/Category, Visit Date, Expected Arrival Time, and Purpose.
4. Click **Submit Pre-Registration**.
5. System generates a unique **Reference Code (`PR-XXXXXX`)** and a downloadable dynamic **QR Pass**.
6. Share the QR pass or reference code with your visitor.
7. *Duplicate Protection:* The system automatically blocks duplicate pass submissions for the same visitor on the same visit date.

---

## 4. Administrator Operational Manual

### 4.1 Onboarding Security Guards (with Photograph & ID Card Proof Document)
1. Log in with Admin credentials (`admin` / `Admin@123`) and navigate to **User Account Management** (`/admin/users`).
2. Click **+ Add Security Guard** in the top action bar.
3. In the `#createGuardModal` popup, enter:
   - Guard Badge ID / Username (e.g. `guard2`)
   - Guard Full Name (e.g. `Rajesh Kumar`)
   - Official Email Address (e.g. `guard2@uohyd.ac.in`)
   - Phone Number (10 digits)
   - Assigned Gate (`North Gate` or `South Gate` - 24×7 Active)
   - Initial Login Password
4. Select files to upload:
   - **Guard Photograph** (`photo_file` — JPG, JPEG, PNG, WEBP)
   - **Guard ID Card / Proof Document** (`id_card_file` — PDF, JPG, JPEG, PNG)
5. Click **Create Guard Account**.
6. The new guard is immediately created, activated, and rendered in the user table with active status, previewable photo, and clickable **"ID Proof"** preview button.

---

### 4.2 Reviewing & Approving Self-Registered Users
1. In **User Account Management**, click the **Pending** tab.
2. Review self-registered Student and Faculty submissions.
3. Click the user row to inspect full profile details, uploaded ID cards, and university credentials.
4. Click **Approve** to activate their account or **Reject** with a mandatory explanation reason.

---

### 4.3 Blacklist Management
1. Navigate to **Blacklist Management** (`/admin/blacklist`).
2. Click **Add Blacklisted Individual**. Enter Name, Phone, Govt ID, and Reason.
3. Once added, any guard attempting to register this individual at any gate will receive an immediate security intercept banner.

---

### 4.4 Data Retention & Archival Configuration
1. Navigate to **System Settings** (`/admin/settings`).
2. Adjust `Retention Period (Days)` (default: 30 days).
3. Click **Run Archival Now** to trigger historical log migration. Active `INSIDE` visitors are permanently exempted from archival.
