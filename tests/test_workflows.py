import re
import unittest
from datetime import datetime, timedelta
from config import Config
from app import create_app, db
from app.models import (
    Role, User, Student, Faculty, Department, Hostel, Gate, EmailOTP,
    VisitorCategory, Visitor, PreRegistration, AccessLog, BlacklistedVisitor, SecurityGuard
)
from app.services import (
    check_member_status, record_visitor_entry, record_exit, check_blacklist, run_archival, send_approval_email,
    expire_past_pre_registrations, validate_user_phone, update_user_pre_registration
)
from app.services.otp_service import LAST_TEST_OTP

class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'

class CampusShieldTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestConfig)
        self.client = self.app.test_client()
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.drop_all()
        db.create_all()
        self._seed_test_data()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def _seed_test_data(self):
        r_admin = Role(name='ADMIN')
        r_guard = Role(name='GUARD')
        r_student = Role(name='STUDENT')
        r_faculty = Role(name='FACULTY')
        db.session.add_all([r_admin, r_guard, r_student, r_faculty])
        db.session.commit()

        dept = Department(code='SCIS', name='School of Computer Sciences')
        gate = Gate(gate_number='North Gate', name='North Gate')
        cat = VisitorCategory(name='Parent / Guardian', type_group='VISITOR')
        cat_guest = VisitorCategory(name='Guest', type_group='VISITOR')
        cat_courier = VisitorCategory(name='Delivery - Courier', type_group='DELIVERY')
        cat_food = VisitorCategory(name='Delivery - Food', type_group='DELIVERY')
        cat_official = VisitorCategory(name='Official Visitor', type_group='VISITOR')
        cat_worker = VisitorCategory(name='Temp Worker - Electrician', type_group='WORKER')
        db.session.add_all([dept, gate, cat, cat_guest, cat_courier, cat_food, cat_official, cat_worker])
        db.session.commit()

        # Active Student (25MCMC27: 2 numbers + 4 letters + 2 numbers)
        u_student_active = User(username='25MCMC27', email='25mcmc27@uohyd.ac.in', role_id=r_student.id, is_active=True, approval_status='APPROVED')
        u_student_active.set_password('Student@123')
        db.session.add(u_student_active)
        db.session.flush()

        s_active = Student(
            user_id=u_student_active.id,
            college_id_number='25MCMC27',
            first_name='Aarav',
            last_name='Sharma',
            department_id=dept.id,
            degree_program='MCA',
            batch_year=2025,
            phone='9876543210',
            id_card_proof_url='/static/uploads/id_cards/proof1.png'
        )

        # Inactive / Rejected Student
        u_student_inactive = User(username='25MCMC99', email='25mcmc99@uohyd.ac.in', role_id=r_student.id, is_active=False, approval_status='REJECTED', rejection_reason='College ID proof mismatch')
        u_student_inactive.set_password('Student@123')
        db.session.add(u_student_inactive)
        db.session.flush()

        s_inactive = Student(
            user_id=u_student_inactive.id,
            college_id_number='25MCMC99',
            first_name='Inactive',
            last_name='Student',
            department_id=dept.id,
            degree_program='MCA',
            batch_year=2025,
            phone='9876543299',
            id_card_proof_url='/static/uploads/id_cards/proof2.png'
        )

        # Active Faculty
        u_fac_active = User(username='UOH-FAC-101', email='kvrao@uohyd.ac.in', role_id=r_faculty.id, is_active=True, approval_status='APPROVED')
        u_fac_active.set_password('Faculty@123')
        db.session.add(u_fac_active)
        db.session.flush()

        f_active = Faculty(
            user_id=u_fac_active.id,
            employee_id='UOH-FAC-101',
            first_name='Dr. K.V.',
            last_name='Rao',
            department_id=dept.id,
            designation='Professor',
            phone='9848011223',
            id_card_proof_url='/static/uploads/id_cards/fac1.png'
        )

        db.session.add_all([s_active, s_inactive, f_active])
        db.session.commit()

    def test_student_registration_validation_rules(self):
        """Tests Student Registration ID regex (2 num + 4 letters + 2 num), email ending with @uohyd.ac.in, and 10-digit phone."""
        # Valid Student ID
        valid_student_id = '25MCMC27'
        self.assertTrue(re.match(r'^\d{2}[A-Za-z]{4}\d{2}$', valid_student_id))

        # Invalid Student IDs
        invalid_ids = ['25MCMC277', 'MCMC2527', '25MCM27', 'INVALID']
        for iid in invalid_ids:
            self.assertFalse(re.match(r'^\d{2}[A-Za-z]{4}\d{2}$', iid))

        # Student Email Domain Validation
        valid_student_email = '25mcmc38@uohyd.ac.in'
        invalid_student_email = 'student@gmail.com'
        self.assertTrue(valid_student_email.endswith('@uohyd.ac.in'))
        self.assertFalse(invalid_student_email.endswith('@uohyd.ac.in'))

        # Phone Number 10 Digits Validation
        valid_phone = '9876543210'
        invalid_phone = '98765'
        self.assertTrue(re.match(r'^\d{10}$', valid_phone))
        self.assertFalse(re.match(r'^\d{10}$', invalid_phone))

    def test_admin_rejection_storage_and_reevaluation(self):
        """Tests that rejected registrations are stored in Rejected section with reason and can be re-evaluated."""
        r_student = Role.query.filter_by(name='STUDENT').first()
        dept = Department.query.first()

        # Create rejected user
        u = User(username='24MSCS01', email='24mscs01@uohyd.ac.in', role_id=r_student.id, is_active=False, approval_status='REJECTED', rejection_reason='Submitted document unclear')
        u.set_password('Password@123')
        db.session.add(u)
        db.session.flush()

        s = Student(user_id=u.id, college_id_number='24MSCS01', first_name='Priya', last_name='Sharma', department_id=dept.id, degree_program='M.Sc CS', batch_year=2024, phone='9123456780')
        db.session.add(s)
        db.session.commit()

        # Verify query in Rejected section
        rejected_users = User.query.filter_by(approval_status='REJECTED').all()
        self.assertIn(u, rejected_users)
        self.assertEqual(u.rejection_reason, 'Submitted document unclear')

        # Admin Re-evaluates & Approves
        u.approval_status = 'APPROVED'
        u.is_active = True
        u.rejection_reason = None
        db.session.commit()

        self.assertEqual(u.approval_status, 'APPROVED')
        self.assertTrue(u.is_active)

    def test_student_and_faculty_gate_check_no_logs(self):
        """Verifies Active/Inactive Student and Faculty gate checks display status without saving AccessLog."""
        initial_log_count = AccessLog.query.count()

        # Active Student
        allowed, msg, s, mtype = check_member_status('25MCMC27')
        self.assertTrue(allowed)
        self.assertIn("Active Student – Entry Allowed", msg)
        self.assertEqual(AccessLog.query.count(), initial_log_count)

        # Inactive Student
        allowed, msg, s, mtype = check_member_status('25MCMC99')
        self.assertFalse(allowed)
        self.assertIn("Inactive Student – Entry Denied", msg)
        self.assertEqual(AccessLog.query.count(), initial_log_count)

    def test_full_profile_registration_and_admin_details(self):
        """Verifies Student and Faculty registration collects full profile fields (like seeded Aarav data) and Admin users page displays them."""
        dept = Department.query.first()
        hostel = Hostel(name='MHK Hostel', capacity=300, warden_contact='+91 40 2313 4001')
        db.session.add(hostel)

        r_admin = Role.query.filter_by(name='ADMIN').first()
        admin_user = User(username='admin', email='admin@uohyd.ac.in', role_id=r_admin.id, is_active=True, approval_status='APPROVED')
        admin_user.set_password('Admin@123')
        db.session.add(admin_user)
        db.session.commit()

        # 1. GET /register renders student and faculty full profile fields
        res_get = self.client.get('/register')
        self.assertEqual(res_get.status_code, 200)
        self.assertIn(b'MHK Hostel', res_get.data)
        self.assertIn(b'degree_program', res_get.data)
        self.assertIn(b'batch_year', res_get.data)
        self.assertIn(b'room_number', res_get.data)
        self.assertIn(b'office_location', res_get.data)

        # 2. Submit Student Registration with full Aarav-style profile data
        res_student = self.client.post('/register', data={
            'role_type': 'STUDENT',
            'college_id': '25MCMC40',
            'first_name': 'Neha',
            'last_name': 'Verma',
            'email': '25mcmc40@uohyd.ac.in',
            'phone': '9876501234',
            'department_id': str(dept.id),
            'degree_program': 'Master of Computer Applications (MCA)',
            'batch_year': '2025',
            'hostel_id': str(hostel.id),
            'room_number': '308',
            'password': 'Password@123',
            'confirm_password': 'Password@123',
        }, follow_redirects=True)
        self.assertEqual(res_student.status_code, 200)

        s = Student.query.filter_by(college_id_number='25MCMC40').first()
        self.assertIsNotNone(s)
        self.assertEqual(s.first_name, 'Neha')
        self.assertEqual(s.last_name, 'Verma')
        self.assertEqual(s.degree_program, 'Master of Computer Applications (MCA)')
        self.assertEqual(s.batch_year, 2025)
        self.assertEqual(s.hostel_id, hostel.id)
        self.assertEqual(s.room_number, '308')

        # Student registration is directly forwarded to Admin in PENDING status (no OTP required)
        self.assertEqual(User.query.filter_by(username='25MCMC40').first().approval_status, 'PENDING')

        # 3. Submit Faculty Registration with designation and office_location
        res_fac = self.client.post('/register', data={
            'role_type': 'FACULTY',
            'college_id': 'UOH-FAC-202',
            'first_name': 'Dr. Meera',
            'last_name': 'Nair',
            'email': 'meera@uohyd.ac.in',
            'phone': '9848099887',
            'department_id': str(dept.id),
            'designation': 'Associate Professor',
            'office_location': 'Room 210, SCIS Building',
            'password': 'Password@123',
            'confirm_password': 'Password@123',
        }, follow_redirects=True)
        self.assertEqual(res_fac.status_code, 200)

        f = Faculty.query.filter_by(employee_id='UOH-FAC-202').first()
        self.assertIsNotNone(f)
        self.assertEqual(f.designation, 'Associate Professor')
        self.assertEqual(f.office_location, 'Room 210, SCIS Building')

        # Faculty registration is directly forwarded to Admin in PENDING status (no OTP required)
        self.assertEqual(User.query.filter_by(username='UOH-FAC-202').first().approval_status, 'PENDING')

        # 4. Login as Admin and verify /admin/dashboard and /admin/users render all submitted details
        self.client.post('/login', data={'username': 'admin', 'password': 'Admin@123'}, follow_redirects=True)
        res_admin_dash = self.client.get('/admin/dashboard')
        self.assertEqual(res_admin_dash.status_code, 200)
        self.assertIn(b'25MCMC40', res_admin_dash.data)
        self.assertIn(b'Check Full Details', res_admin_dash.data)

        pending_student_user = User.query.filter_by(username='25MCMC40').first()
        res_admin_review = self.client.get(f'/admin/users?status=PENDING&review={pending_student_user.id}')
        self.assertEqual(res_admin_review.status_code, 200)
        self.assertIn(f'detailsModal{pending_student_user.id}'.encode(), res_admin_review.data)
        self.assertIn(b'Master of Computer Applications (MCA)', res_admin_review.data)
        self.assertIn(b'MHK Hostel', res_admin_review.data)
        self.assertIn(b'308', res_admin_review.data)

        res_admin_users = self.client.get('/admin/users')
        self.assertEqual(res_admin_users.status_code, 200)
        self.assertIn(b'Associate Professor', res_admin_users.data)
        self.assertIn(b'Room 210, SCIS Building', res_admin_users.data)

    def test_prereg_past_date_rejection_and_auto_cancellation(self):
        """Verifies past-date pre-registrations are blocked on creation and existing past-date passes auto-cancel."""
        dept = Department.query.first()
        cat = VisitorCategory.query.first()
        gate = Gate.query.first()
        student_user = User.query.filter_by(username='25MCMC27').first()
        yesterday = (datetime.now().date() - timedelta(days=1)).strftime('%Y-%m-%d')
        today = datetime.now().date().strftime('%Y-%m-%d')

        # 1. Login as student and attempt past-date pre-registration -> rejected
        self.client.post('/login', data={'username': '25MCMC27', 'password': 'Student@123'}, follow_redirects=True)
        self.client.post('/student/pre-register', data={
            'visitor_name': 'Old Visitor',
            'visitor_phone': '9111222333',
            'category_id': str(cat.id),
            'relationship': 'Friend',
            'purpose': 'Past date test',
            'visit_date': yesterday,
        }, follow_redirects=True)
        self.assertIsNone(PreRegistration.query.filter_by(visitor_name='Old Visitor').first())

        # 2. Submit valid today pre-registration -> accepted
        self.client.post('/student/pre-register', data={
            'visitor_name': 'Today Visitor',
            'visitor_phone': '9111222444',
            'category_id': str(cat.id),
            'relationship': 'Parent',
            'purpose': 'Valid today test',
            'visit_date': today,
        }, follow_redirects=True)
        self.assertIsNotNone(PreRegistration.query.filter_by(visitor_name='Today Visitor').first())

        # 3. Existing PreRegistration with visit_date < today auto-cancels on dashboard load & blocks gate entry
        past_pre = PreRegistration(
            reference_code='PR-999001',
            created_by_user_id=student_user.id,
            visitor_name='Expired Guest',
            visitor_phone='9222333444',
            category_id=cat.id,
            purpose='Expired meeting',
            visit_date=datetime.now().date() - timedelta(days=1),
            status='PRE_REGISTERED'
        )
        db.session.add(past_pre)
        db.session.commit()

        res_dash = self.client.get('/student/dashboard')
        self.assertEqual(res_dash.status_code, 200)
        db.session.refresh(past_pre)
        self.assertEqual(past_pre.status, 'CANCELLED')

        ok, msg = record_visitor_entry({
            'full_name': 'Expired Guest',
            'phone': '9222333444',
            'person_type': 'VISITOR',
        }, gate.id, pre_reg_code='PR-999001')
        self.assertFalse(ok)
        self.assertIn('CANCELLED', msg)

    def test_registration_phone_strict_digits_and_no_duplicates(self):
        """Verifies user registration phone rejects spaces, special chars, non-digits, and duplicate phone numbers."""
        dept = Department.query.first()

        invalid_phones = [
            '98765 43210',   # space
            ' 9876543210',   # leading space
            '98765-4321',    # special char
            '+919876543',    # special char
            '98765abcde',    # letters
            '12345',         # wrong length
        ]
        for bad_phone in invalid_phones:
            self.assertIsNotNone(validate_user_phone(bad_phone))

        # Reject spaces / special characters via HTTP POST /register
        self.client.post('/register', data={
            'role_type': 'STUDENT',
            'college_id': '25MCMC51',
            'first_name': 'Bad',
            'last_name': 'Phone',
            'email': '25mcmc51@uohyd.ac.in',
            'phone': '98765 43210',
            'department_id': str(dept.id),
            'degree_program': 'MCA',
            'batch_year': '2025',
            'password': 'Password@123',
            'confirm_password': 'Password@123',
        }, follow_redirects=True)
        self.assertIsNone(User.query.filter_by(username='25MCMC51').first())

        # Reject duplicate phone number (9876543210 already belongs to Aarav Sharma)
        self.client.post('/register', data={
            'role_type': 'STUDENT',
            'college_id': '25MCMC52',
            'first_name': 'Dup',
            'last_name': 'Phone',
            'email': '25mcmc52@uohyd.ac.in',
            'phone': '9876543210',
            'department_id': str(dept.id),
            'degree_program': 'MCA',
            'batch_year': '2025',
            'password': 'Password@123',
            'confirm_password': 'Password@123',
        }, follow_redirects=True)
        self.assertIsNone(User.query.filter_by(username='25MCMC52').first())

    def test_user_delete_pre_registration(self):
        """Verifies Student and Faculty can delete their own unvisited pre-registrations, and checked-in or others' passes are protected."""
        cat = VisitorCategory.query.first()
        gate = Gate.query.first()
        today = datetime.now().date()
        student_user = User.query.filter_by(username='25MCMC27').first()
        faculty_user = User.query.filter_by(username='UOH-FAC-101').first()

        # Create unvisited student pass and unvisited faculty pass
        pre_s = PreRegistration(
            reference_code='PR-777001',
            created_by_user_id=student_user.id,
            visitor_name='Not Coming Guest',
            visitor_phone='9333444555',
            category_id=cat.id,
            purpose='Cancelled visit',
            visit_date=today,
            status='PRE_REGISTERED'
        )
        pre_f = PreRegistration(
            reference_code='PR-777002',
            created_by_user_id=faculty_user.id,
            visitor_name='Faculty Cancelled Guest',
            visitor_phone='9333444666',
            category_id=cat.id,
            purpose='Meeting postponed',
            visit_date=today,
            status='PRE_REGISTERED'
        )
        pre_checked = PreRegistration(
            reference_code='PR-777003',
            created_by_user_id=student_user.id,
            visitor_name='Checked In Guest',
            visitor_phone='9333444777',
            category_id=cat.id,
            purpose='Already arrived',
            visit_date=today,
            status='PRE_REGISTERED'
        )
        pre_approved = PreRegistration(
            reference_code='PR-777004',
            created_by_user_id=student_user.id,
            visitor_name='Guard Approved Guest',
            visitor_phone='9333444888',
            category_id=cat.id,
            purpose='Guard approved pass',
            visit_date=today,
            status='APPROVED'
        )
        db.session.add_all([pre_s, pre_f, pre_checked, pre_approved])
        db.session.commit()

        # Check in pre_checked so it becomes CHECKED_IN with an AccessLog
        ok, _ = record_visitor_entry({
            'full_name': 'Checked In Guest',
            'phone': '9333444777',
            'person_type': 'VISITOR',
        }, gate.id, pre_reg_code='PR-777003')
        self.assertTrue(ok)

        # Student deletes own unvisited pre-reg -> deleted
        self.client.post('/login', data={'username': '25MCMC27', 'password': 'Student@123'}, follow_redirects=True)
        res_del = self.client.post(f'/student/delete-prereg/{pre_s.id}', follow_redirects=True)
        self.assertEqual(res_del.status_code, 200)
        self.assertIsNone(PreRegistration.query.filter_by(reference_code='PR-777001').first())

        # Student cannot delete faculty's pre-reg, checked-in pre-reg, or guard-approved pre-reg
        self.client.post(f'/student/delete-prereg/{pre_f.id}', follow_redirects=True)
        self.assertIsNotNone(PreRegistration.query.filter_by(reference_code='PR-777002').first())
        self.client.post(f'/student/delete-prereg/{pre_checked.id}', follow_redirects=True)
        self.assertIsNotNone(PreRegistration.query.filter_by(reference_code='PR-777003').first())
        res_app_del = self.client.post(f'/student/delete-prereg/{pre_approved.id}', follow_redirects=True)
        self.assertIsNotNone(PreRegistration.query.filter_by(reference_code='PR-777004').first())
        self.assertIn(b'Guard Approved', res_app_del.data)

        # Faculty deletes own unvisited pre-reg -> deleted
        self.client.get('/logout', follow_redirects=True)
        self.client.post('/login', data={'username': 'UOH-FAC-101', 'password': 'Faculty@123'}, follow_redirects=True)
        res_fdel = self.client.post(f'/faculty/delete-prereg/{pre_f.id}', follow_redirects=True)
        self.assertEqual(res_fdel.status_code, 200)
        self.assertIsNone(PreRegistration.query.filter_by(reference_code='PR-777002').first())

    def test_visitor_phone_compulsory_and_strict_digits(self):
        """Verifies visitor phone is compulsory and rejects spaces/special chars in pre-registration and guard walk-in registration."""
        cat = VisitorCategory.query.first()
        gate = Gate.query.first()
        today = datetime.now().date().strftime('%Y-%m-%d')

        self.client.post('/login', data={'username': '25MCMC27', 'password': 'Student@123'}, follow_redirects=True)
        for bad_phone in ['', '91112 22333', '91112-2233', '+919111222']:
            self.client.post('/student/pre-register', data={
                'visitor_name': f'BadPhone {bad_phone}',
                'visitor_phone': bad_phone,
                'category_id': str(cat.id),
                'purpose': 'Visit test',
                'visit_date': today,
            }, follow_redirects=True)
            self.assertIsNone(PreRegistration.query.filter_by(visitor_name=f'BadPhone {bad_phone}').first())

        # Guard walk-in check-in rejects missing/invalid phone
        for bad_phone in ['', '98765 43210', '98765-4321']:
            ok, msg = record_visitor_entry({
                'full_name': 'Walkin Bad Phone',
                'phone': bad_phone,
                'person_type': 'VISITOR',
            }, gate.id)
            self.assertFalse(ok)
            self.assertIn('Visitor Phone Number', msg)

    def test_guard_verify_member_light_contrast(self):
        """Verifies guard member verification page uses light-theme high-contrast cards without dark bg-dark overlays."""
        r_guard = Role.query.filter_by(name='GUARD').first()
        guard_user = User(username='guard1', email='guard1@uohyd.ac.in', role_id=r_guard.id, is_active=True, approval_status='APPROVED')
        guard_user.set_password('Guard@123')
        db.session.add(guard_user)
        db.session.commit()

        self.client.post('/login', data={'username': 'guard1', 'password': 'Guard@123'}, follow_redirects=True)
        res = self.client.post('/guard/verify-member', data={'college_id': '25MCMC27'}, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Aarav Sharma', res.data)
        self.assertIn(b'p-3 bg-light rounded-3 border', res.data)
        self.assertNotIn(b'bg-dark', res.data)

    def test_notifications_drawer_right_bell_icon(self):
        """Verifies Student and Faculty dashboards move Gate Arrival Alerts to a right-side bell drawer."""
        from app.services import create_notification

        student_user = User.query.filter_by(username='25MCMC27').first()
        faculty_user = User.query.filter_by(username='UOH-FAC-101').first()
        create_notification(student_user.id, 'Visitor Arrived', 'Gate Test Visitor has arrived at Main Gate.')
        create_notification(faculty_user.id, 'Guest Checked In', 'Official Guest Dr. Rao checked in.')

        # Check Student Dashboard
        self.client.post('/login', data={'username': '25MCMC27', 'password': 'Student@123'}, follow_redirects=True)
        res_stu = self.client.get('/student/dashboard')
        self.assertEqual(res_stu.status_code, 200)
        self.assertIn(b'data-bs-target="#notificationsDrawer"', res_stu.data)
        self.assertIn(b'fa-bell', res_stu.data)
        self.assertIn(b'offcanvas offcanvas-end', res_stu.data)
        self.assertIn(b'Gate Arrival Alerts & Security Notifications', res_stu.data)
        self.assertIn(b'Gate Test Visitor has arrived at Main Gate.', res_stu.data)
        self.client.get('/logout', follow_redirects=True)

        # Check Faculty Dashboard
        self.client.post('/login', data={'username': 'UOH-FAC-101', 'password': 'Faculty@123'}, follow_redirects=True)
        res_fac = self.client.get('/faculty/dashboard')
        self.assertEqual(res_fac.status_code, 200)
        self.assertIn(b'data-bs-target="#notificationsDrawer"', res_fac.data)
        self.assertIn(b'fa-bell', res_fac.data)
        self.assertIn(b'offcanvas offcanvas-end', res_fac.data)
        self.assertIn(b'Gate Arrival Alerts & Security Notifications', res_fac.data)
        self.assertIn(b'Official Guest Dr. Rao checked in.', res_fac.data)

    def test_guard_walkin_live_camera_only_multi_photo(self):
        """Verifies walk-in registration enforces live camera capture only (no storage file uploads) with person, vehicle, extra photos, remove & recapture."""
        import io
        import os
        import base64

        r_guard = Role.query.filter_by(name='GUARD').first()
        guard_user = User(username='guard_cam', email='guardcam@uohyd.ac.in', role_id=r_guard.id, is_active=True, approval_status='APPROVED')
        guard_user.set_password('Guard@123')
        db.session.add(guard_user)
        db.session.commit()

        self.client.post('/login', data={'username': 'guard_cam', 'password': 'Guard@123'}, follow_redirects=True)

        # 1. Verify form has NO file upload inputs and renders live-camera multi-photo + remove/recapture UI
        res_get = self.client.get('/guard/register-visitor')
        self.assertEqual(res_get.status_code, 200)
        self.assertNotIn(b'type="file"', res_get.data)
        self.assertNotIn(b'name="person_photo_file"', res_get.data)
        self.assertNotIn(b'name="vehicle_photo_file"', res_get.data)
        self.assertNotIn(b'name="extra_photo_files"', res_get.data)
        self.assertIn(b'capturePersonPhoto()', res_get.data)
        self.assertIn(b'captureVehiclePhoto()', res_get.data)
        self.assertIn(b'recapturePersonPhoto()', res_get.data)
        self.assertIn(b'recaptureVehiclePhoto()', res_get.data)
        self.assertIn(b'clearPersonPhoto()', res_get.data)
        self.assertIn(b'clearVehiclePhoto()', res_get.data)
        self.assertIn(b'clearAllExtraPhotos()', res_get.data)
        self.assertIn(b'id="hasVehicleToggle"', res_get.data)
        self.assertIn(b'id="vehicleCaptureSection" class="d-none', res_get.data)
        self.assertIn(b'id="extraCaptureSection" class="d-none', res_get.data)
        self.assertIn(b'initWebcam()', res_get.data)

        # Minimal valid 1x1 PNG bytes encoded as live webcam data URL
        png_bytes = base64.b64decode(
            'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
        )
        cam_data_url = 'data:image/png;base64,' + base64.b64encode(png_bytes).decode('ascii')

        # 2. Attempting to upload a file from storage is rejected by backend security check
        res_file_reject = self.client.post(
            '/guard/register-visitor',
            data={
                'person_type': 'VISITOR',
                'full_name': 'Blocked Storage Upload',
                'phone': '9123456780',
                'purpose': 'Should reject file upload',
                'person_photo_file': (io.BytesIO(png_bytes), 'from_disk.png'),
            },
            content_type='multipart/form-data',
            follow_redirects=True
        )
        self.assertEqual(res_file_reject.status_code, 200)
        self.assertIn(b'live camera only', res_file_reject.data)
        self.assertIsNone(Visitor.query.filter_by(phone='9123456780').first())

        saved_files = []
        try:
            # 3. Submit walk-in with live camera person photo, live vehicle photo, and two extra live photos
            res_post = self.client.post(
                '/guard/register-visitor',
                data={
                    'person_type': 'VISITOR',
                    'full_name': 'Kiran Walkin',
                    'phone': '9123456789',
                    'vehicle_number': 'TS09CD9876',
                    'purpose': 'Deliver parcel to South Campus',
                    'photo_url': cam_data_url,
                    'vehicle_photo_data': cam_data_url,
                    'extra_photo_data': [cam_data_url, cam_data_url],
                },
                follow_redirects=True
            )
            self.assertEqual(res_post.status_code, 200)
            self.assertIn(b'Visitor Entry Approved!', res_post.data)

            visitor = Visitor.query.filter_by(phone='9123456789').first()
            self.assertIsNotNone(visitor)
            self.assertIsNotNone(visitor.photo_url)
            self.assertTrue(visitor.photo_url.startswith('/static/uploads/visitors/person_'))
            self.assertIsNotNone(visitor.vehicle_photo_url)
            self.assertTrue(visitor.vehicle_photo_url.startswith('/static/uploads/visitors/vehicle_'))
            self.assertEqual(len(visitor.extra_photo_list), 2)
            for url in [visitor.photo_url, visitor.vehicle_photo_url] + visitor.extra_photo_list:
                rel = url.lstrip('/')
                abs_path = os.path.join(self.app.root_path, rel)
                self.assertTrue(os.path.exists(abs_path), f"Expected saved file at {abs_path}")
                saved_files.append(abs_path)

            # 4. Verify verify-visitor and active-inside show person, vehicle, and additional photos
            res_verify = self.client.get('/guard/verify-visitor?search=9123456789', follow_redirects=True)
            self.assertEqual(res_verify.status_code, 200)
            self.assertIn(visitor.photo_url.encode(), res_verify.data)
            self.assertIn(visitor.vehicle_photo_url.encode(), res_verify.data)
            self.assertIn(b'Additional Photos (2)', res_verify.data)

            res_inside = self.client.get('/guard/active-inside')
            self.assertEqual(res_inside.status_code, 200)
            self.assertIn(visitor.full_name.encode(), res_inside.data)
            self.assertIn(b'<th>VISITOR NAME</th>', res_inside.data)
            self.assertIn(b'Active', res_inside.data)

            log = AccessLog.query.filter_by(visitor_id=visitor.id).first()
            res_inside_detail = self.client.get(f'/guard/visitor-log/{log.id}?partial=1')
            self.assertEqual(res_inside_detail.status_code, 200)
            self.assertIn(visitor.photo_url.encode(), res_inside_detail.data)
            self.assertIn(visitor.vehicle_photo_url.encode(), res_inside_detail.data)
            self.assertIn(b'Additional Photos (2)', res_inside_detail.data)
        finally:
            for fpath in saved_files:
                if os.path.exists(fpath):
                    os.remove(fpath)

    def test_lan_http_redirects_to_https_mirror_for_camera(self):
        """Plain HTTP LAN requests redirect to HTTPS mirror :5443 while localhost stays HTTP."""
        r_guard = Role.query.filter_by(name='GUARD').first()
        guard_user = User(username='guard_redir', email='guardredir@uohyd.ac.in', role_id=r_guard.id, is_active=True, approval_status='APPROVED')
        guard_user.set_password('Guard@123')
        db.session.add(guard_user)
        db.session.commit()

        self.app.config['HTTPS_MIRROR_PORT'] = 5443
        try:
            self.client.post('/login', data={'username': 'guard_redir', 'password': 'Guard@123'}, follow_redirects=True)

            res_lan = self.client.get(
                '/guard/register-visitor?tab=walkin',
                base_url='http://10.8.139.28:5000',
                follow_redirects=False
            )
            self.assertEqual(res_lan.status_code, 302)
            self.assertEqual(res_lan.location, 'https://10.8.139.28:5443/guard/register-visitor?tab=walkin')

            res_local = self.client.get(
                '/guard/register-visitor',
                base_url='http://localhost:5000',
                follow_redirects=False
            )
            self.assertEqual(res_local.status_code, 200)
        finally:
            self.app.config.pop('HTTPS_MIRROR_PORT', None)

    def test_guard_walkin_host_id_validation_and_uppercase_ids(self):
        """Walk-in rejects wrong/inactive host IDs, accepts active website users, and auto-uppercases ID card numbers."""
        r_guard = Role.query.filter_by(name='GUARD').first()
        r_stu = Role.query.filter_by(name='STUDENT').first()
        dept = Department.query.first()

        guard_user = User(username='guard_hostchk', email='guardhost@uohyd.ac.in', role_id=r_guard.id, is_active=True, approval_status='APPROVED')
        guard_user.set_password('Guard@123')

        pending_user = User(username='26MCMC88', email='26mcmc88@uohyd.ac.in', role_id=r_stu.id, is_active=False, approval_status='PENDING')
        pending_user.set_password('Pending@123')
        db.session.add_all([guard_user, pending_user])
        db.session.flush()

        pending_stu = Student(
            user_id=pending_user.id,
            college_id_number='26MCMC88',
            first_name='Pending',
            last_name='Student',
            department_id=dept.id,
            degree_program='MCA',
            batch_year=2026,
            phone='9777888999'
        )
        db.session.add(pending_stu)
        db.session.commit()

        self.client.post('/login', data={'username': 'guard_hostchk', 'password': 'Guard@123'}, follow_redirects=True)

        # 1. ID card lookup page renders auto-uppercase class and normalizes lowercase ID check
        res_vm_get = self.client.get('/guard/verify-member')
        self.assertEqual(res_vm_get.status_code, 200)
        self.assertIn(b'auto-uppercase-id', res_vm_get.data)
        res_vm_post = self.client.post('/guard/verify-member', data={'college_id': '25mcmc27'}, follow_redirects=True)
        self.assertEqual(res_vm_post.status_code, 200)
        self.assertIn(b'25MCMC27', res_vm_post.data)
        self.assertIn(b'Aarav Sharma', res_vm_post.data)

        # 2. /api/lookup-member normalizes lowercase ID and enforces active + approved check
        api_ok = self.client.get('/api/lookup-member/25mcmc27')
        self.assertEqual(api_ok.status_code, 200)
        self.assertTrue(api_ok.get_json()['is_active'])
        self.assertEqual(api_ok.get_json()['college_id'], '25MCMC27')

        api_pending = self.client.get('/api/lookup-member/26mcmc88')
        self.assertEqual(api_pending.status_code, 200)
        self.assertFalse(api_pending.get_json()['is_active'])

        api_missing = self.client.get('/api/lookup-member/99ZZZZ99')
        self.assertEqual(api_missing.status_code, 404)

        # 3. Walk-in with wrong Host ID is rejected (not registered)
        res_wrong = self.client.post('/guard/register-visitor', data={
            'person_type': 'VISITOR',
            'host_college_id': '99zzzz99',
            'full_name': 'Wrong Host Visitor',
            'phone': '9111222334',
            'purpose': 'Testing wrong host ID'
        }, follow_redirects=True)
        self.assertEqual(res_wrong.status_code, 200)
        self.assertIn(b'Invalid Host ID', res_wrong.data)
        self.assertIsNone(Visitor.query.filter_by(phone='9111222334').first())

        # 4. Walk-in with pending/inactive Host ID is rejected (not registered)
        res_inactive = self.client.post('/guard/register-visitor', data={
            'person_type': 'VISITOR',
            'host_college_id': '26mcmc88',
            'full_name': 'Inactive Host Visitor',
            'phone': '9111222335',
            'purpose': 'Testing pending host ID'
        }, follow_redirects=True)
        self.assertEqual(res_inactive.status_code, 200)
        self.assertIn(b'not an active/approved CampusShield user', res_inactive.data)
        self.assertIsNone(Visitor.query.filter_by(phone='9111222335').first())

        # 5. Walk-in WITHOUT person photo is rejected (even when Host ID is valid)
        res_no_photo = self.client.post('/guard/register-visitor', data={
            'person_type': 'VISITOR',
            'host_college_id': '25mcmc27',
            'full_name': 'Missing Photo Visitor',
            'phone': '9111222337',
            'purpose': 'Testing missing person photo rejection'
        }, follow_redirects=True)
        self.assertEqual(res_no_photo.status_code, 200)
        self.assertIn(b'Person Current Photo is compulsory', res_no_photo.data)
        self.assertIsNone(Visitor.query.filter_by(phone='9111222337').first())

        # 6. Walk-in with valid active Host ID (typed lowercase) AND live person photo succeeds
        import base64
        import os
        png_bytes = base64.b64decode(
            'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
        )
        cam_data_url = 'data:image/png;base64,' + base64.b64encode(png_bytes).decode('ascii')

        res_valid = self.client.post('/guard/register-visitor', data={
            'person_type': 'VISITOR',
            'host_college_id': '25mcmc27',
            'full_name': 'Valid Host Visitor',
            'phone': '9111222336',
            'govt_id_number': 'abcpk1234q',
            'vehicle_number': 'ts09ab1234',
            'photo_url': cam_data_url,
            'purpose': 'Academic consultation'
        }, follow_redirects=True)
        self.assertEqual(res_valid.status_code, 200)
        self.assertIn(b'Visitor Entry Approved!', res_valid.data)
        saved_v = Visitor.query.filter_by(phone='9111222336').first()
        self.assertIsNotNone(saved_v)
        try:
            self.assertEqual(saved_v.govt_id_number, 'ABCPK1234Q')
            self.assertEqual(saved_v.vehicle_number, 'TS09AB1234')
            aarav_user = User.query.filter_by(username='25MCMC27').first()
            saved_log = AccessLog.query.filter_by(visitor_id=saved_v.id).first()
            self.assertIsNotNone(saved_log)
            self.assertEqual(saved_log.host_user_id, aarav_user.id)
        finally:
            if saved_v and saved_v.photo_url:
                abs_photo = os.path.join(self.app.root_path, saved_v.photo_url.lstrip('/'))
                if os.path.exists(abs_photo):
                    os.remove(abs_photo)

    def test_guard_shared_entry_exit_records_across_guards(self):
        """All guards see shared visitor entries/exits, Registered By Guard, Still Inside/Exited, Exit Gate, and Exit Guard."""
        import base64
        import os
        from app.models import SecurityGuard

        r_guard = Role.query.filter_by(name='GUARD').first()
        north_gate = Gate.query.first()
        south_gate = Gate(gate_number='South Gate', name='South Gate')
        db.session.add(south_gate)
        db.session.flush()

        u_alpha = User(username='UOH-SG-101', email='alpha@uohyd.ac.in', role_id=r_guard.id, is_active=True, approval_status='APPROVED')
        u_alpha.set_password('Guard@123')
        u_beta = User(username='UOH-SG-102', email='beta@uohyd.ac.in', role_id=r_guard.id, is_active=True, approval_status='APPROVED')
        u_beta.set_password('Guard@123')
        db.session.add_all([u_alpha, u_beta])
        db.session.flush()

        sg_alpha = SecurityGuard(
            user_id=u_alpha.id, badge_number='UOH-SG-101', first_name='Ramesh', last_name='Alpha',
            assigned_gate_id=north_gate.id, phone='9800000101'
        )
        sg_beta = SecurityGuard(
            user_id=u_beta.id, badge_number='UOH-SG-102', first_name='Suresh', last_name='Beta',
            assigned_gate_id=south_gate.id, phone='9800000102'
        )
        db.session.add_all([sg_alpha, sg_beta])
        db.session.commit()

        png_bytes = base64.b64decode(
            'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
        )
        cam_data_url = 'data:image/png;base64,' + base64.b64encode(png_bytes).decode('ascii')

        saved_photo_abs = None
        try:
            # 1. Guard Alpha registers Visitor A at Main Gate
            self.client.post('/login', data={'username': 'UOH-SG-101', 'password': 'Guard@123'}, follow_redirects=True)
            res_reg = self.client.post('/guard/register-visitor', data={
                'person_type': 'VISITOR',
                'full_name': 'Meena SharedVisitor',
                'phone': '9111333444',
                'photo_url': cam_data_url,
                'purpose': 'Shared record visibility check'
            }, follow_redirects=True)
            self.assertEqual(res_reg.status_code, 200)
            self.assertIn(b'Visitor Entry Approved!', res_reg.data)

            visitor = Visitor.query.filter_by(phone='9111333444').first()
            self.assertIsNotNone(visitor)
            saved_photo_abs = os.path.join(self.app.root_path, visitor.photo_url.lstrip('/'))
            log = AccessLog.query.filter_by(visitor_id=visitor.id).first()
            self.assertIsNotNone(log)
            self.assertEqual(log.guard_id, sg_alpha.id)

            # Guard Alpha sees only the 3 clean status filter options (All / Still Inside / Exited)
            res_alpha_inside = self.client.get('/guard/entry-logs?status=INSIDE')
            self.assertEqual(res_alpha_inside.status_code, 200)
            self.assertIn(b'Meena SharedVisitor', res_alpha_inside.data)
            self.assertIn(b'All (1)', res_alpha_inside.data)
            self.assertIn(b'Still Inside (1)', res_alpha_inside.data)
            self.assertIn(b'Exited (0)', res_alpha_inside.data)
            self.assertNotIn(b'Registered by Me', res_alpha_inside.data)
            self.assertNotIn(b"All Guards' Entries", res_alpha_inside.data)
            self.client.get('/logout', follow_redirects=True)

            # 2. Guard Beta logs in and sees Guard Alpha's visitor in shared records, dashboard, and detail view
            self.client.post('/login', data={'username': 'UOH-SG-102', 'password': 'Guard@123'}, follow_redirects=True)
            res_beta_all = self.client.get('/guard/entry-logs')
            self.assertEqual(res_beta_all.status_code, 200)
            self.assertIn(b'Meena SharedVisitor', res_beta_all.data)
            self.assertIn(b'<th>VISITOR NAME</th>', res_beta_all.data)
            self.assertIn(b'<th>ENTRY GATE</th>', res_beta_all.data)
            self.assertIn(b'<th>EXIT GATE</th>', res_beta_all.data)
            self.assertIn(b'<th>CURRENT STATUS</th>', res_beta_all.data)

            res_beta_detail = self.client.get(f'/guard/visitor-log/{log.id}?partial=1')
            self.assertEqual(res_beta_detail.status_code, 200)
            self.assertIn(b'Ramesh Alpha', res_beta_detail.data)
            self.assertIn(b'UOH-SG-101', res_beta_detail.data)

            # Exited filter shows nothing before exit is recorded
            res_beta_exited = self.client.get('/guard/entry-logs?status=EXITED')
            self.assertEqual(res_beta_exited.status_code, 200)
            self.assertNotIn(b'Meena SharedVisitor', res_beta_exited.data)

            # Guard Beta records Visitor A's exit via South Gate
            res_exit = self.client.post(f'/guard/record-exit/{log.id}', data={
                'exit_gate_id': str(south_gate.id),
                'next': 'entry_logs'
            }, follow_redirects=True)
            self.assertEqual(res_exit.status_code, 200)
            self.assertIn(b'Exited', res_exit.data)
            self.assertIn(b'South Gate', res_exit.data)
            self.client.get('/logout', follow_redirects=True)

            # 3. Guard Alpha logs back in and sees Exited + South Gate in list, and Exit Guard Suresh Beta in detail view
            self.client.post('/login', data={'username': 'UOH-SG-101', 'password': 'Guard@123'}, follow_redirects=True)
            res_alpha_after = self.client.get('/guard/entry-logs?scope=all')
            self.assertEqual(res_alpha_after.status_code, 200)
            self.assertIn(b'Meena SharedVisitor', res_alpha_after.data)
            self.assertIn(b'Exited', res_alpha_after.data)
            self.assertIn(b'South Gate', res_alpha_after.data)
            self.assertNotIn(b'Suresh Beta', res_alpha_after.data)

            res_alpha_dash = self.client.get('/guard/dashboard')
            self.assertEqual(res_alpha_dash.status_code, 200)
            self.assertIn(b'Visitor List (All Guards)', res_alpha_dash.data)
            self.assertIn(b'Meena SharedVisitor', res_alpha_dash.data)
            self.assertIn(b'South Gate', res_alpha_dash.data)
            self.assertIn(b'Exited', res_alpha_dash.data)
            self.assertNotIn(b'Suresh Beta', res_alpha_dash.data)

            res_detail = self.client.get(f'/guard/visitor-log/{log.id}?partial=1')
            self.assertEqual(res_detail.status_code, 200)
            self.assertIn(b'Suresh Beta', res_detail.data)
            self.assertIn(b'UOH-SG-102', res_detail.data)
        finally:
            if saved_photo_abs and os.path.exists(saved_photo_abs):
                os.remove(saved_photo_abs)

    def test_uoh_only_two_24x7_gates_south_and_north(self):
        """Verifies login/footer and gate setup enforce only two 24x7 gates: South Gate and North Gate."""
        res_login = self.client.get('/login')
        self.assertEqual(res_login.status_code, 200)
        self.assertIn(b'South Gate:', res_login.data)
        self.assertIn(b'North Gate:', res_login.data)
        self.assertIn(b'24x7 Open', res_login.data)
        self.assertIn(b'South Gate (24x7 Active)', res_login.data)
        self.assertIn(b'North Gate (24x7 Active)', res_login.data)
        self.assertNotIn(b'Main Gate', res_login.data)
        self.assertNotIn(b'06:00 AM', res_login.data)

    def test_entry_logs_display_host_for_prereg_and_walkin_with_host(self):
        """Pre-registered entries show Host Name/ID + Guard; Walk-in shows Guard and also Host Name/ID if provided."""
        import base64
        import os
        from app.models import SecurityGuard

        r_guard = Role.query.filter_by(name='GUARD').first()
        north_gate = Gate.query.first()
        cat = VisitorCategory.query.first()
        stu_user = User.query.filter_by(username='25MCMC27').first()

        u_guard = User(username='UOH-SG-201', email='sg201@uohyd.ac.in', role_id=r_guard.id, is_active=True, approval_status='APPROVED')
        u_guard.set_password('Guard@123')
        db.session.add(u_guard)
        db.session.flush()

        sg = SecurityGuard(
            user_id=u_guard.id, badge_number='UOH-SG-201', first_name='Kiran', last_name='Sentinel',
            assigned_gate_id=north_gate.id, phone='9800000201'
        )
        pre = PreRegistration(
            reference_code='PR-555001',
            created_by_user_id=stu_user.id,
            visitor_name='PreReg Guest One',
            visitor_phone='9444555661',
            category_id=cat.id,
            purpose='Meet Aarav',
            visit_date=datetime.now().date(),
            status='PRE_REGISTERED'
        )
        db.session.add_all([sg, pre])
        db.session.commit()

        png_bytes = base64.b64decode(
            'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
        )
        cam_data_url = 'data:image/png;base64,' + base64.b64encode(png_bytes).decode('ascii')

        saved_files = []
        try:
            self.client.post('/login', data={'username': 'UOH-SG-201', 'password': 'Guard@123'}, follow_redirects=True)

            # 1. Check in pre-registered visitor
            res_pre = self.client.post(f'/guard/checkin-prereg/{pre.id}', follow_redirects=True)
            self.assertEqual(res_pre.status_code, 200)

            # 2. Walk-in visitor WITH Host ID 25MCMC27
            res_walk_host = self.client.post('/guard/register-visitor', data={
                'person_type': 'VISITOR',
                'host_college_id': '25MCMC27',
                'full_name': 'Walkin WithHost',
                'phone': '9444555662',
                'photo_url': cam_data_url,
                'purpose': 'Project review'
            }, follow_redirects=True)
            self.assertEqual(res_walk_host.status_code, 200)

            # 3. Walk-in visitor WITHOUT Host ID
            res_walk_nohost = self.client.post('/guard/register-visitor', data={
                'person_type': 'DELIVERY',
                'full_name': 'Walkin DeliveryOnly',
                'phone': '9444555663',
                'photo_url': cam_data_url,
                'purpose': 'Parcel drop'
            }, follow_redirects=True)
            self.assertEqual(res_walk_nohost.status_code, 200)

            for p in ('9444555662', '9444555663'):
                v = Visitor.query.filter_by(phone=p).first()
                if v and v.photo_url:
                    saved_files.append(os.path.join(self.app.root_path, v.photo_url.lstrip('/')))

            res_logs = self.client.get('/guard/entry-logs?scope=all')
            self.assertEqual(res_logs.status_code, 200)
            html = res_logs.data.decode('utf-8')
            self.assertIn('PreReg Guest One', html)
            self.assertIn('Walkin WithHost', html)
            self.assertIn('Walkin DeliveryOnly', html)
            self.assertIn('<th>VISITOR NAME</th>', html)

            # Detail view for pre-registered entry shows Host + Pre-Reg Pass + Guard
            pre_log = AccessLog.query.filter_by(pre_registration_id=pre.id).first()
            d_pre = self.client.get(f'/guard/visitor-log/{pre_log.id}?partial=1').data.decode('utf-8')
            self.assertIn('Pre-Registered (PR-555001)', d_pre)
            self.assertIn('Aarav Sharma', d_pre)
            self.assertIn('25MCMC27', d_pre)
            self.assertIn('Kiran Sentinel', d_pre)

            # Detail view for walk-in WITH host shows Walk-In + Host + Guard
            v_host = Visitor.query.filter_by(phone='9444555662').first()
            walk_host_log = AccessLog.query.filter_by(visitor_id=v_host.id).first()
            d_wh = self.client.get(f'/guard/visitor-log/{walk_host_log.id}?partial=1').data.decode('utf-8')
            self.assertIn('Walk-In', d_wh)
            self.assertIn('Aarav Sharma', d_wh)
            self.assertIn('25MCMC27', d_wh)
            self.assertIn('Kiran Sentinel', d_wh)
        finally:
            for fpath in saved_files:
                if os.path.exists(fpath):
                    os.remove(fpath)

    def test_guard_dashboard_minimal_and_visitor_row_detail_view(self):
        """Guard dashboard shows only Name, Entry Gate, Exit Gate, Status across all guards; clicking row reveals full details."""
        import base64
        import os
        from datetime import time
        from app.models import SecurityGuard

        r_guard = Role.query.filter_by(name='GUARD').first()
        north_gate = Gate.query.filter_by(name='North Gate').first()
        south_gate = Gate(gate_number='South Gate', name='South Gate', is_active=True)
        db.session.add(south_gate)
        db.session.flush()
        cat = VisitorCategory.query.first()
        stu_user = User.query.filter_by(username='25MCMC27').first()

        u_g1 = User(username='UOH-SG-401', email='sg401@uohyd.ac.in', role_id=r_guard.id, is_active=True, approval_status='APPROVED')
        u_g1.set_password('Guard@123')
        u_g2 = User(username='UOH-SG-402', email='sg402@uohyd.ac.in', role_id=r_guard.id, is_active=True, approval_status='APPROVED')
        u_g2.set_password('Guard@123')
        db.session.add_all([u_g1, u_g2])
        db.session.flush()

        sg1 = SecurityGuard(
            user_id=u_g1.id, badge_number='UOH-SG-401', first_name='Ravi', last_name='GateOne',
            assigned_gate_id=north_gate.id, phone='9800000401'
        )
        sg2 = SecurityGuard(
            user_id=u_g2.id, badge_number='UOH-SG-402', first_name='Mohan', last_name='GateTwo',
            assigned_gate_id=south_gate.id, phone='9800000402'
        )
        pre = PreRegistration(
            reference_code='PR-777001',
            created_by_user_id=stu_user.id,
            visitor_name='PreReg Detailed Guest',
            visitor_phone='9444777001',
            govt_id_type='Aadhaar Card',
            govt_id_number='999988887777',
            vehicle_number='TS09XY9999',
            category_id=cat.id,
            relationship='Father',
            purpose='Hostel Room Shifting',
            visit_date=datetime.now().date(),
            expected_arrival=time(10, 30),
            expected_departure=time(17, 0),
            destination_info='Tagore Hostel Room 204',
            status='PRE_REGISTERED'
        )
        db.session.add_all([sg1, sg2, pre])
        db.session.commit()

        png_bytes = base64.b64decode(
            'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
        )
        cam_data_url = 'data:image/png;base64,' + base64.b64encode(png_bytes).decode('ascii')

        saved_files = []
        try:
            # Guard 1 logs a walk-in visitor with captured photo & checks in pre-registered visitor
            self.client.post('/login', data={'username': 'UOH-SG-401', 'password': 'Guard@123'}, follow_redirects=True)
            res_w = self.client.post('/guard/register-visitor', data={
                'person_type': 'VISITOR',
                'full_name': 'Walkin Minimal Guest',
                'phone': '9444777002',
                'govt_id_type': 'PAN Card',
                'govt_id_number': 'ABCDE1234F',
                'address': 'Gachibowli, Hyderabad',
                'vehicle_number': 'TS07ZZ1111',
                'photo_url': cam_data_url,
                'purpose': 'Admissions Office'
            }, follow_redirects=True)
            self.assertEqual(res_w.status_code, 200)

            walkin_v = Visitor.query.filter_by(phone='9444777002').first()
            self.assertIsNotNone(walkin_v)
            if walkin_v.photo_url:
                saved_files.append(os.path.join(self.app.root_path, walkin_v.photo_url.lstrip('/')))
            walkin_log = AccessLog.query.filter_by(visitor_id=walkin_v.id).first()

            res_p = self.client.post(f'/guard/checkin-prereg/{pre.id}', data={'gate_id': str(north_gate.id)}, follow_redirects=True)
            self.assertEqual(res_p.status_code, 200)
            prereg_log = AccessLog.query.filter_by(pre_registration_id=pre.id).first()
            self.assertIsNotNone(prereg_log)
            self.client.get('/logout', follow_redirects=True)

            # Guard 2 logs in, sees the exact same shared minimal dashboard list (both visitors visible)
            self.client.post('/login', data={'username': 'UOH-SG-402', 'password': 'Guard@123'}, follow_redirects=True)
            res_dash = self.client.get('/guard/dashboard')
            self.assertEqual(res_dash.status_code, 200)
            dash_html = res_dash.data.decode('utf-8')

            self.assertIn('<th>VISITOR NAME</th>', dash_html)
            self.assertIn('<th>ENTRY GATE</th>', dash_html)
            self.assertIn('<th>EXIT GATE</th>', dash_html)
            self.assertIn('<th>CURRENT STATUS</th>', dash_html)
            self.assertIn('Walkin Minimal Guest', dash_html)
            self.assertIn('PreReg Detailed Guest', dash_html)
            # Minimal dashboard hides phones, host/pre-reg info, and guard names from main table
            self.assertNotIn('9444777002', dash_html)
            self.assertNotIn('Tagore Hostel Room 204', dash_html)
            self.assertNotIn('Ravi GateOne', dash_html)
            self.assertNotIn('Aarav Sharma', dash_html)

            # Guard 2 records exit for Walkin Minimal Guest via South Gate
            res_exit = self.client.post(f'/guard/record-exit/{walkin_log.id}', data={
                'exit_gate_id': str(south_gate.id),
                'next': 'dashboard'
            }, follow_redirects=True)
            self.assertEqual(res_exit.status_code, 200)
            self.assertIn(b'All (2)', res_exit.data)
            self.assertIn(b'Still Inside (1)', res_exit.data)
            self.assertIn(b'Exited (1)', res_exit.data)

            res_inside_only = self.client.get('/guard/dashboard?status=INSIDE').data.decode('utf-8')
            self.assertIn('PreReg Detailed Guest', res_inside_only)
            self.assertNotIn('Walkin Minimal Guest', res_inside_only)

            res_exited_only = self.client.get('/guard/dashboard?status=EXITED').data.decode('utf-8')
            self.assertIn('Walkin Minimal Guest', res_exited_only)
            self.assertNotIn('PreReg Detailed Guest', res_exited_only)

            # Detailed view for Walkin Minimal Guest (clicked row) contains photo, complete details, entry & exit details + exit guard
            res_walkin_detail = self.client.get(f'/guard/visitor-log/{walkin_log.id}?partial=1')
            self.assertEqual(res_walkin_detail.status_code, 200)
            w_html = res_walkin_detail.data.decode('utf-8')
            self.assertIn(walkin_v.photo_url, w_html)
            self.assertIn('9444777002', w_html)
            self.assertIn('ABCDE1234F', w_html)
            self.assertIn('Gachibowli, Hyderabad', w_html)
            self.assertIn('TS07ZZ1111', w_html)
            self.assertIn('North Gate', w_html)
            self.assertIn('South Gate', w_html)
            self.assertIn('Mohan GateTwo', w_html)
            self.assertIn('UOH-SG-402', w_html)

            # Detailed view for PreReg Detailed Guest contains host student details & all pre-registration info
            res_prereg_detail = self.client.get(f'/guard/visitor-log/{prereg_log.id}?partial=1')
            self.assertEqual(res_prereg_detail.status_code, 200)
            p_html = res_prereg_detail.data.decode('utf-8')
            self.assertIn('Aarav Sharma', p_html)
            self.assertIn('25MCMC27', p_html)
            self.assertIn('School of Computer Sciences', p_html)
            self.assertIn('PR-777001', p_html)
            self.assertIn('Father', p_html)
            self.assertIn('Hostel Room Shifting', p_html)
            self.assertIn('Tagore Hostel Room 204', p_html)
            self.assertIn('10:30 AM', p_html)
            self.assertIn('05:00 PM', p_html)
            self.assertIn('Ravi GateOne', p_html)
        finally:
            for fpath in saved_files:
                if os.path.exists(fpath):
                    os.remove(fpath)

    def test_admin_portal_dashboard_audit_toggles_and_master_data(self):
        """Tests Admin dashboard recent_events, Master Data navbar links, user/gate/blacklist toggles, duplicate guards, and settings validation."""
        from app.models import AuditLog, SecurityGuard, SystemSetting

        r_admin = Role.query.filter_by(name='ADMIN').first()
        r_guard = Role.query.filter_by(name='GUARD').first()

        admin_user = User(
            username='admin_portal_tester',
            email='admin_tester@uohyd.ac.in',
            role_id=r_admin.id,
            is_active=True,
            approval_status='APPROVED'
        )
        admin_user.set_password('Admin@123')
        db.session.add(admin_user)
        db.session.commit()

        # Login as Admin
        res_login = self.client.post('/login', data={
            'username': 'admin_portal_tester',
            'password': 'Admin@123'
        }, follow_redirects=True)
        self.assertEqual(res_login.status_code, 200)

        # 1. Admin Dashboard renders recent AuditLog events & Master Data nav links
        audit_entry = AuditLog(
            user_id=admin_user.id,
            action='TEST_ADMIN_AUDIT',
            details='Verified dashboard recent_events rendering'
        )
        db.session.add(audit_entry)
        db.session.commit()

        res_dash = self.client.get('/admin/dashboard')
        self.assertEqual(res_dash.status_code, 200)
        dash_html = res_dash.data.decode('utf-8')
        self.assertIn('TEST_ADMIN_AUDIT', dash_html)
        self.assertIn('Master Data', dash_html)
        self.assertIn('/admin/departments', dash_html)
        self.assertIn('/admin/hostels', dash_html)
        self.assertIn('/admin/gates', dash_html)

        # 2. Creating a GUARD user without full_name still creates SecurityGuard profile;
        #    modal strictly allows creating only GUARD profiles (no Student/Faculty/Admin in create modal)
        res_users_ui = self.client.get('/admin/users')
        users_ui_html = res_users_ui.data.decode('utf-8')
        self.assertIn('+ Add Security Guard', users_ui_html)
        self.assertIn('Add Security Guard Account', users_ui_html)
        self.assertNotIn('<option value="STUDENT">', users_ui_html)
        self.assertNotIn('<option value="FACULTY">', users_ui_html)
        self.assertNotIn('<option value="ADMIN">', users_ui_html)

        res_create_guard = self.client.post('/admin/users', data={
            'action': 'create_user',
            'username': 'guard_noname',
            'email': 'guard_noname@uohyd.ac.in',
            'password': 'Guard@123',
            'full_name': '',
            'phone': ''
        }, follow_redirects=True)
        self.assertEqual(res_create_guard.status_code, 200)
        created_guard_user = User.query.filter_by(username='guard_noname').first()
        self.assertIsNotNone(created_guard_user)
        self.assertEqual(created_guard_user.role_name, 'GUARD')
        created_guard_profile = SecurityGuard.query.filter_by(user_id=created_guard_user.id).first()
        self.assertIsNotNone(created_guard_profile)

        # Deactivate guard and verify INACTIVE badge + Activate button appear
        res_deact = self.client.post('/admin/users', data={
            'action': 'toggle_active',
            'user_id': str(created_guard_user.id)
        }, follow_redirects=True)
        self.assertEqual(res_deact.status_code, 200)
        db.session.refresh(created_guard_user)
        self.assertFalse(created_guard_user.is_active)
        users_html = res_deact.data.decode('utf-8')
        self.assertIn('INACTIVE', users_html)
        self.assertIn('Activate', users_html)
        self.assertIn('Current Admin', users_html)

        # Attempt self-deactivation -> blocked, admin remains active
        res_self = self.client.post('/admin/users', data={
            'action': 'toggle_active',
            'user_id': str(admin_user.id)
        }, follow_redirects=True)
        self.assertEqual(res_self.status_code, 200)
        db.session.refresh(admin_user)
        self.assertTrue(admin_user.is_active)

        # 3. Blacklist add -> deactivate ('remove') -> reactivate
        res_bl_add = self.client.post('/admin/blacklist', data={
            'action': 'add',
            'name': 'Banned Intruder',
            'phone': '9111222333',
            'govt_id': 'pan1234xyz',
            'reason': 'Unauthorized entry attempt'
        }, follow_redirects=True)
        self.assertEqual(res_bl_add.status_code, 200)
        bl_entry = BlacklistedVisitor.query.filter_by(name='Banned Intruder').first()
        self.assertIsNotNone(bl_entry)
        self.assertEqual(bl_entry.govt_id_number, 'PAN1234XYZ')
        self.assertEqual(bl_entry.status, 'ACTIVE')
        self.assertIn('BLACKLISTED', res_bl_add.data.decode('utf-8'))

        res_bl_rm = self.client.post('/admin/blacklist', data={
            'action': 'remove',
            'bl_id': str(bl_entry.id)
        }, follow_redirects=True)
        self.assertEqual(res_bl_rm.status_code, 200)
        db.session.refresh(bl_entry)
        self.assertEqual(bl_entry.status, 'INACTIVE')
        bl_rm_html = res_bl_rm.data.decode('utf-8')
        self.assertIn('INACTIVE', bl_rm_html)
        self.assertIn('Reactivate', bl_rm_html)

        res_bl_re = self.client.post('/admin/blacklist', data={
            'action': 'reactivate',
            'bl_id': str(bl_entry.id)
        }, follow_redirects=True)
        self.assertEqual(res_bl_re.status_code, 200)
        db.session.refresh(bl_entry)
        self.assertEqual(bl_entry.status, 'ACTIVE')

        # 4. Duplicate Department, Hostel, Gate handled without 500 + Gate toggle
        res_dup_dept = self.client.post('/admin/departments', data={
            'action': 'add',
            'code': 'scis',
            'name': 'Duplicate SCIS'
        }, follow_redirects=True)
        self.assertEqual(res_dup_dept.status_code, 200)
        self.assertEqual(Department.query.filter_by(code='SCIS').count(), 1)

        res_hostel_1 = self.client.post('/admin/hostels', data={
            'action': 'add',
            'name': 'Tagore Hostel',
            'warden_name': 'Dr. Warden',
            'capacity': '200'
        }, follow_redirects=True)
        self.assertEqual(res_hostel_1.status_code, 200)
        res_hostel_dup = self.client.post('/admin/hostels', data={
            'action': 'add',
            'name': 'Tagore Hostel',
            'warden_name': 'Dr. Another',
            'capacity': '150'
        }, follow_redirects=True)
        self.assertEqual(res_hostel_dup.status_code, 200)
        self.assertEqual(Hostel.query.filter_by(name='Tagore Hostel').count(), 1)

        res_gate_dup = self.client.post('/admin/gates', data={
            'action': 'add',
            'gate_number': 'North Gate',
            'name': 'Duplicate North'
        }, follow_redirects=True)
        self.assertEqual(res_gate_dup.status_code, 200)
        self.assertEqual(Gate.query.filter_by(gate_number='North Gate').count(), 1)

        north_gate = Gate.query.filter_by(gate_number='North Gate').first()
        res_gate_toggle = self.client.post('/admin/gates', data={
            'action': 'toggle',
            'gate_id': str(north_gate.id)
        }, follow_redirects=True)
        self.assertEqual(res_gate_toggle.status_code, 200)
        db.session.refresh(north_gate)
        self.assertFalse(north_gate.is_active)
        self.assertIn('INACTIVE', res_gate_toggle.data.decode('utf-8'))

        # 5. Settings bounds validation (rejects out-of-range, accepts valid)
        res_set_bad = self.client.post('/admin/settings', data={
            'action': 'update_settings',
            'retention_period_days': '3'
        }, follow_redirects=True)
        self.assertEqual(res_set_bad.status_code, 200)
        setting_after_bad = SystemSetting.query.filter_by(key='retention_period_days').first()
        self.assertIsNone(setting_after_bad)

        res_set_ok = self.client.post('/admin/settings', data={
            'action': 'update_settings',
            'retention_period_days': '90'
        }, follow_redirects=True)
        self.assertEqual(res_set_ok.status_code, 200)
        setting_after_ok = SystemSetting.query.filter_by(key='retention_period_days').first()
        self.assertIsNotNone(setting_after_ok)
        self.assertEqual(setting_after_ok.value, '90')

    def test_admin_visitor_records_read_only_and_dashboard_redirect(self):
        """Tests that Admin views visitor records read-only without exit actions, 'Back to Dashboard' returns to Admin Dashboard, and /guard/dashboard redirects Admin to /admin/dashboard."""
        r_admin = Role.query.filter_by(name='ADMIN').first()
        r_guard = Role.query.filter_by(name='GUARD').first()
        gate = Gate.query.first()
        cat = VisitorCategory.query.first()

        # Create Admin User
        u_admin = User(username='admin_records_mgr', email='admin_mgr@uohyd.ac.in', role_id=r_admin.id, is_active=True, approval_status='APPROVED')
        u_admin.set_password('Admin@123')

        # Create Guard User & Profile
        u_guard = User(username='UOH-SG-555', email='guard555@uohyd.ac.in', role_id=r_guard.id, is_active=True, approval_status='APPROVED')
        u_guard.set_password('Guard@123')
        db.session.add_all([u_admin, u_guard])
        db.session.commit()

        sec_guard = SecurityGuard(user_id=u_guard.id, badge_number='UOH-SG-555', first_name='Guard', last_name='FiftyFive', assigned_gate_id=gate.id, phone='9000555555')
        db.session.add(sec_guard)

        # Create an Active Visitor currently inside campus
        visitor = Visitor(full_name='Campus Guest Alpha', phone='9888111222', govt_id_number='PAN1122ABC', address='Hyderabad')
        db.session.add(visitor)
        db.session.commit()

        active_log = AccessLog(
            access_id_code='LOG-TEST-9988',
            person_type='VISITOR',
            visitor_id=visitor.id,
            gate_id=gate.id,
            guard_id=sec_guard.id,
            entry_time=datetime.utcnow() - timedelta(minutes=45),
            status='INSIDE'
        )
        db.session.add(active_log)
        db.session.commit()

        # 1. Login as Admin
        self.client.post('/login', data={'username': 'admin_records_mgr', 'password': 'Admin@123'}, follow_redirects=True)

        # Visiting /guard/dashboard as Admin redirects to /admin/dashboard
        res_guard_dash = self.client.get('/guard/dashboard', follow_redirects=False)
        self.assertEqual(res_guard_dash.status_code, 302)
        self.assertIn('/admin/dashboard', res_guard_dash.headers.get('Location', ''))

        # Visiting /guard/entry-logs as Admin:
        res_logs = self.client.get('/guard/entry-logs')
        self.assertEqual(res_logs.status_code, 200)
        logs_html = res_logs.data.decode('utf-8')
        # Back to Dashboard links to /admin/dashboard
        self.assertIn('href="/admin/dashboard"', logs_html)
        # Walk-in Entry button is hidden for Admin
        self.assertNotIn('Walk-in Entry', logs_html)
        # Top Admin navbar contains Visitor Logs link
        self.assertIn('Visitor Logs', logs_html)

        # Admin checks visitor details row (partial modal view)
        res_detail_partial = self.client.get(f'/guard/visitor-log/{active_log.id}?partial=1')
        self.assertEqual(res_detail_partial.status_code, 200)
        partial_html = res_detail_partial.data.decode('utf-8')
        self.assertIn('Campus Guest Alpha', partial_html)
        self.assertIn('9888111222', partial_html)
        # Must NOT show Record Exit form or button
        self.assertNotIn('action="/guard/record-exit/', partial_html)
        self.assertNotIn('Record Exit', partial_html)
        self.assertIn('Exit recording is restricted to Security Guards', partial_html)

        # Admin checks full page visitor details
        res_detail_full = self.client.get(f'/guard/visitor-log/{active_log.id}?next=entry_logs')
        self.assertEqual(res_detail_full.status_code, 200)
        full_html = res_detail_full.data.decode('utf-8')
        self.assertIn('Back to Visitor Records', full_html)
        self.assertNotIn('Back to Guard Dashboard', full_html)
        self.assertNotIn('Record Exit', full_html)

        # Admin tries to POST to /guard/record-exit -> blocked by backend
        res_admin_exit = self.client.post(f'/guard/record-exit/{active_log.id}', data={
            'exit_gate_id': str(gate.id),
            'next': 'entry_logs'
        }, follow_redirects=True)
        self.assertEqual(res_admin_exit.status_code, 200)
        self.assertIn('Access Denied: Exit recording can only be performed by Security Guards', res_admin_exit.data.decode('utf-8'))
        db.session.refresh(active_log)
        self.assertEqual(active_log.status, 'INSIDE')

        # 2. Logout Admin, Login as Guard
        self.client.get('/logout')
        self.client.post('/login', data={'username': 'UOH-SG-555', 'password': 'Guard@123'}, follow_redirects=True)

        # Guard on /guard/entry-logs sees Walk-in Entry and Back to Dashboard -> /guard/dashboard
        res_guard_logs = self.client.get('/guard/entry-logs')
        guard_logs_html = res_guard_logs.data.decode('utf-8')
        self.assertIn('Walk-in Entry', guard_logs_html)
        self.assertIn('href="/guard/dashboard"', guard_logs_html)

        # Guard checks visitor details row -> sees Record Exit button
        res_guard_detail = self.client.get(f'/guard/visitor-log/{active_log.id}?partial=1')
        guard_detail_html = res_guard_detail.data.decode('utf-8')
        self.assertIn('Record Exit', guard_detail_html)
        self.assertIn(f'action="/guard/record-exit/{active_log.id}"', guard_detail_html)

        # Guard records exit -> succeeds
        res_guard_record = self.client.post(f'/guard/record-exit/{active_log.id}', data={
            'exit_gate_id': str(gate.id),
            'next': 'entry_logs'
        }, follow_redirects=True)
        self.assertEqual(res_guard_record.status_code, 200)
        db.session.refresh(active_log)
        self.assertEqual(active_log.status, 'EXITED')
        self.assertIn('Visitor Exit Recorded', res_guard_record.data.decode('utf-8'))

    def test_admin_search_user_by_college_id(self):
        """Tests that Admin can search any user by College ID / Username across Student, Faculty, and Guard accounts."""
        r_admin = Role.query.filter_by(name='ADMIN').first()
        admin_search_user = User(
            username='admin_search_agent',
            email='admin_search@uohyd.ac.in',
            role_id=r_admin.id,
            is_active=True,
            approval_status='APPROVED'
        )
        admin_search_user.set_password('Admin@123')
        db.session.add(admin_search_user)
        db.session.commit()

        # Login as Admin
        self.client.post('/login', data={'username': 'admin_search_agent', 'password': 'Admin@123'}, follow_redirects=True)

        # 1. Base Users Page renders search input
        res_users = self.client.get('/admin/users')
        self.assertEqual(res_users.status_code, 200)
        html_users = res_users.data.decode('utf-8')
        self.assertIn('name="q"', html_users)
        self.assertIn('Search user by College ID', html_users)

        # 2. Search by Student College ID: '25MCMC27'
        res_search_student = self.client.get('/admin/users?q=25MCMC27')
        self.assertEqual(res_search_student.status_code, 200)
        html_search_student = res_search_student.data.decode('utf-8')
        self.assertIn('data-college-id="25MCMC27"', html_search_student)
        self.assertIn('Aarav Sharma', html_search_student)
        self.assertNotIn('data-college-id="UOH-FAC-101"', html_search_student)
        self.assertIn('Search results for College ID: <strong>"25MCMC27"</strong>', html_search_student)

        # 3. Case-insensitive search by partial College ID: 'mcmc'
        res_search_partial = self.client.get('/admin/users?q=mcmc')
        self.assertEqual(res_search_partial.status_code, 200)
        html_search_partial = res_search_partial.data.decode('utf-8')
        self.assertIn('data-college-id="25MCMC27"', html_search_partial)
        self.assertIn('data-college-id="25MCMC99"', html_search_partial)
        self.assertNotIn('data-college-id="UOH-FAC-101"', html_search_partial)

        # 4. Search by Faculty Employee/College ID: 'UOH-FAC-101'
        res_search_fac = self.client.get('/admin/users?q=UOH-FAC-101')
        self.assertEqual(res_search_fac.status_code, 200)
        html_search_fac = res_search_fac.data.decode('utf-8')
        self.assertIn('data-college-id="UOH-FAC-101"', html_search_fac)
        self.assertIn('Dr. K.V. Rao', html_search_fac)
        self.assertNotIn('data-college-id="25MCMC27"', html_search_fac)

        # 5. Search combined with Status Filter: 'status=REJECTED&q=25MCMC'
        res_search_filtered = self.client.get('/admin/users?status=REJECTED&q=25MCMC')
        self.assertEqual(res_search_filtered.status_code, 200)
        html_search_filtered = res_search_filtered.data.decode('utf-8')
        self.assertIn('data-college-id="25MCMC99"', html_search_filtered)
        self.assertNotIn('data-college-id="25MCMC27"', html_search_filtered)

        # 6. Search for non-existent College ID: 'NONEXISTENT999'
        res_search_empty = self.client.get('/admin/users?q=NONEXISTENT999')
        self.assertEqual(res_search_empty.status_code, 200)
        html_search_empty = res_search_empty.data.decode('utf-8')
        self.assertIn('No user found matching College ID <strong>"NONEXISTENT999"</strong>', html_search_empty)

    def test_guard_verify_member_shows_full_user_details(self):
        """Verifies that when a guard checks any user ID, the page displays comprehensive user details."""
        r_guard = Role.query.filter_by(name='GUARD').first()
        guard_user = User.query.filter_by(username='guard_detail_tester').first()
        if not guard_user:
            guard_user = User(username='guard_detail_tester', email='guard_detail@uohyd.ac.in', role_id=r_guard.id, is_active=True, approval_status='APPROVED')
            guard_user.set_password('Guard@123')
            db.session.add(guard_user)
            db.session.flush()
            gate = Gate.query.filter_by(name='North Gate').first()
            guard_profile = SecurityGuard(
                user_id=guard_user.id,
                badge_number='UOH-SG-777',
                first_name='Vikram',
                last_name='Rathore',
                assigned_gate_id=gate.id if gate else None,
                phone='9849007777'
            )
            db.session.add(guard_profile)
            db.session.commit()

        # Login as Guard
        self.client.get('/logout')
        self.client.post('/login', data={'username': 'guard_detail_tester', 'password': 'Guard@123'}, follow_redirects=True)

        # 1. Check Active Student '25MCMC27'
        res_stu = self.client.post('/guard/verify-member', data={'college_id': '25mcmc27'}, follow_redirects=True)
        self.assertEqual(res_stu.status_code, 200)
        html_stu = res_stu.data.decode('utf-8')
        self.assertIn('Aarav Sharma', html_stu)
        self.assertIn('25MCMC27', html_stu)
        self.assertIn('9876543210', html_stu)
        self.assertIn('25mcmc27@uohyd.ac.in', html_stu)
        self.assertIn('School of Computer Sciences', html_stu)
        self.assertIn('MCA', html_stu)
        self.assertIn('2025', html_stu)
        self.assertIn('Active Student – Entry Allowed', html_stu)
        self.assertIn('proof1.png', html_stu)
        self.assertIn('Approved User', html_stu)
        self.assertIn('ACTIVE', html_stu)
        self.assertIn('data-bs-target="#photoZoomModal"', html_stu)
        self.assertIn('data-bs-target="#idProofZoomModal"', html_stu)

        # 2. Check Inactive / Rejected Student '25MCMC99'
        res_rej = self.client.post('/guard/verify-member', data={'college_id': '25MCMC99'}, follow_redirects=True)
        self.assertEqual(res_rej.status_code, 200)
        html_rej = res_rej.data.decode('utf-8')
        self.assertIn('Inactive Student', html_rej)
        self.assertIn('25MCMC99', html_rej)
        self.assertIn('Inactive Student – Entry Denied', html_rej)
        self.assertIn('College ID proof mismatch', html_rej)
        self.assertIn('Rejected Account', html_rej)
        self.assertIn('INACTIVE', html_rej)
        self.assertIn('proof2.png', html_rej)

        # 3. Check Active Faculty 'UOH-FAC-101'
        res_fac = self.client.post('/guard/verify-member', data={'college_id': 'uoh-fac-101'}, follow_redirects=True)
        self.assertEqual(res_fac.status_code, 200)
        html_fac = res_fac.data.decode('utf-8')
        self.assertIn('Dr. K.V. Rao', html_fac)
        self.assertIn('UOH-FAC-101', html_fac)
        self.assertIn('Professor', html_fac)
        self.assertIn('9848011223', html_fac)
        self.assertIn('kvrao@uohyd.ac.in', html_fac)
        self.assertIn('Active Faculty – Entry Allowed', html_fac)
        self.assertIn('fac1.png', html_fac)

        # 4. Check Security Guard badge 'UOH-SG-777'
        res_guard = self.client.post('/guard/verify-member', data={'college_id': 'UOH-SG-777'}, follow_redirects=True)
        self.assertEqual(res_guard.status_code, 200)
        html_guard = res_guard.data.decode('utf-8')
        self.assertIn('Vikram Rathore', html_guard)
        self.assertIn('UOH-SG-777', html_guard)
        self.assertIn('9849007777', html_guard)
        self.assertIn('guard_detail@uohyd.ac.in', html_guard)
        self.assertIn('SECURITY GUARD', html_guard)
        self.assertIn('Active Security Guard – Entry Allowed', html_guard)

    def test_preregistration_valid_id_optional_and_guard_view_person_not_added_or_none(self):
        """Tests that pre-registration provides Valid ID options and shows 'Person not added or none' when not provided."""
        cat = VisitorCategory.query.first()
        today_str = datetime.now().date().strftime('%Y-%m-%d')

        # 1. Login as Student and check pre-registration form has Valid ID and Vehicle fields
        self.client.get('/logout')
        self.client.post('/login', data={'username': '25MCMC27', 'password': 'Student@123'}, follow_redirects=True)
        res_form = self.client.get('/student/pre-register')
        self.assertEqual(res_form.status_code, 200)
        html_form = res_form.data.decode('utf-8')
        self.assertIn('name="govt_id_type"', html_form)
        self.assertIn('name="govt_id_number"', html_form)
        self.assertIn('VALID ID TYPE', html_form)
        self.assertIn('name="vehicle_number"', html_form)
        self.assertIn('VEHICLE DETAILS', html_form)

        # 2. Pre-register visitor WITHOUT ID (empty govt_id_number and empty govt_id_type)
        res_noid = self.client.post('/student/pre-register', data={
            'visitor_name': 'Guest Without ID',
            'visitor_phone': '9111222331',
            'category_id': str(cat.id),
            'relationship': 'Friend',
            'visit_date': today_str,
            'purpose': 'Project Discussion',
            'govt_id_type': '',
            'govt_id_number': '',
            'vehicle_number': ''
        }, follow_redirects=True)
        self.assertEqual(res_noid.status_code, 200)

        pre_noid = PreRegistration.query.filter_by(visitor_phone='9111222331').first()
        self.assertIsNotNone(pre_noid)
        self.assertIsNone(pre_noid.govt_id_number)

        # 3. Pre-register visitor WITH ID
        res_withid = self.client.post('/student/pre-register', data={
            'visitor_name': 'Guest With Aadhaar',
            'visitor_phone': '9111222332',
            'category_id': str(cat.id),
            'relationship': 'Uncle',
            'visit_date': today_str,
            'purpose': 'Family visit',
            'govt_id_type': 'Aadhaar Card',
            'govt_id_number': '1234-5678-9012',
            'vehicle_number': 'TS09XY9999'
        }, follow_redirects=True)
        self.assertEqual(res_withid.status_code, 200)

        pre_withid = PreRegistration.query.filter_by(visitor_phone='9111222332').first()
        self.assertIsNotNone(pre_withid)
        self.assertEqual(pre_withid.govt_id_type, 'Aadhaar Card')
        self.assertEqual(pre_withid.govt_id_number, '1234-5678-9012')

        # 4. Check Student Dashboard shows 'Check Details & Pass' and modal displays full submitted details
        res_dash = self.client.get('/student/dashboard')
        self.assertEqual(res_dash.status_code, 200)
        html_dash = res_dash.data.decode('utf-8')
        self.assertIn('Check Details & Pass', html_dash)
        self.assertIn('Submitted Registration Details', html_dash)
        self.assertIn('Person not added or none', html_dash)
        self.assertIn('No Vehicle (Pedestrian / Walking)', html_dash)
        self.assertIn('1234-5678-9012', html_dash)
        self.assertIn('TS09XY9999', html_dash)
        self.assertIn('Family visit', html_dash)
        self.assertIn('Uncle', html_dash)

        # 5. Login as Guard
        self.client.get('/logout')
        r_guard = Role.query.filter_by(name='GUARD').first()
        guard = User.query.filter_by(username='guard1').first()
        if not guard:
            guard = User(username='guard1', email='guard1@uohyd.ac.in', role_id=r_guard.id, is_active=True, approval_status='APPROVED')
            guard.set_password('Guard@123')
            db.session.add(guard)
            db.session.commit()
        self.client.post('/login', data={'username': 'guard1', 'password': 'Guard@123'}, follow_redirects=True)

        # 6. Verify in Guard Scanner view (/guard/verify-visitor)
        # 6a. Search visitor WITHOUT ID & WITHOUT Vehicle
        res_guard_noid = self.client.get(f'/guard/verify-visitor?search={pre_noid.reference_code}')
        self.assertEqual(res_guard_noid.status_code, 200)
        html_guard_noid = res_guard_noid.data.decode('utf-8')
        self.assertIn('Person not added or none', html_guard_noid)
        self.assertIn('No Vehicle / Pedestrian', html_guard_noid)

        # 6b. Search visitor WITH ID & WITH Vehicle
        res_guard_withid = self.client.get(f'/guard/verify-visitor?search={pre_withid.reference_code}')
        self.assertEqual(res_guard_withid.status_code, 200)
        html_guard_withid = res_guard_withid.data.decode('utf-8')
        self.assertIn('Aadhaar Card', html_guard_withid)
        self.assertIn('1234-5678-9012', html_guard_withid)
        self.assertIn('TS09XY9999', html_guard_withid)

        # 7. Check Guard Pre-Registrations Table (/guard/pre-registrations)
        res_pre_table = self.client.get('/guard/pre-registrations')
        self.assertEqual(res_pre_table.status_code, 200)
        html_pre_table = res_pre_table.data.decode('utf-8')
        self.assertIn('VALID ID', html_pre_table)
        self.assertIn('VEHICLE NO', html_pre_table)
        self.assertIn('Person not added or none', html_pre_table)
        self.assertIn('No Vehicle', html_pre_table)
        self.assertIn('1234-5678-9012', html_pre_table)
        self.assertIn('TS09XY9999', html_pre_table)

        # 8. Check In visitor without ID and inspect Visitor Record Details modal/page
        res_checkin = self.client.post(f'/guard/checkin-prereg/{pre_noid.id}', follow_redirects=True)
        self.assertEqual(res_checkin.status_code, 200)

        log = AccessLog.query.filter_by(pre_registration_id=pre_noid.id).first()
        self.assertIsNotNone(log)
        res_detail = self.client.get(f'/guard/visitor-log/{log.id}')
        self.assertEqual(res_detail.status_code, 200)
        html_detail = res_detail.data.decode('utf-8')
        self.assertIn('Person not added or none', html_detail)

    def test_preregistration_edit_allowed_before_verification_and_locked_after_entry(self):
        """
        Tests that users can edit/correct pre-registration details before verification,
        and once the guard verifies the visitor / records entry, details are permanently locked.
        """
        cat = VisitorCategory.query.filter_by(type_group='VISITOR').first()
        today_str = datetime.now().date().strftime('%Y-%m-%d')

        # 1. Login as Student (Aarav Sharma - 25MCMC27)
        res_login = self.client.post('/login', data={'username': '25MCMC27', 'password': 'Student@123'}, follow_redirects=True)
        self.assertEqual(res_login.status_code, 200)

        # 2. Create Pre-Registration with initial / typo details
        res_create = self.client.post('/student/pre-register', data={
            'visitor_name': 'Incorect Name',
            'visitor_phone': '9811223344',
            'category_id': str(cat.id),
            'relationship': 'Cousn',
            'visit_date': today_str,
            'govt_id_type': '',
            'govt_id_number': '',
            'has_vehicle_choice': 'no',
            'vehicle_number': '',
            'purpose': 'Project consultation'
        }, follow_redirects=True)
        self.assertEqual(res_create.status_code, 200)

        pre = PreRegistration.query.filter_by(visitor_phone='9811223344').first()
        self.assertIsNotNone(pre)
        self.assertEqual(pre.visitor_name, 'Incorect Name')
        self.assertEqual(pre.status, 'PRE_REGISTERED')

        # 3. Check Student Dashboard shows Edit button and Edit Details in modal
        res_dash = self.client.get('/student/dashboard')
        self.assertEqual(res_dash.status_code, 200)
        html_dash = res_dash.data.decode('utf-8')
        self.assertIn(f'/student/edit-prereg/{pre.id}', html_dash)
        self.assertIn('Edit Details', html_dash)

        # 4. Access GET /student/edit-prereg/<id> before guard verification
        res_edit_page = self.client.get(f'/student/edit-prereg/{pre.id}')
        self.assertEqual(res_edit_page.status_code, 200)
        html_edit = res_edit_page.data.decode('utf-8')
        self.assertIn('Incorect Name', html_edit)
        self.assertIn('Pre-Verification Modification Policy', html_edit)
        self.assertIn('SAVE & UPDATE PRE-REGISTRATION', html_edit)

        # 5. Submit validation errors: invalid phone (non-10 digits)
        res_invalid = self.client.post(f'/student/edit-prereg/{pre.id}', data={
            'visitor_name': 'Corrected Name',
            'visitor_phone': '981122',
            'category_id': str(cat.id),
            'relationship': 'Cousin',
            'visit_date': today_str,
            'govt_id_type': 'PAN Card',
            'govt_id_number': 'ABCDE1234F',
            'has_vehicle_choice': 'yes',
            'vehicle_number': 'TS09AB1234',
            'purpose': 'Corrected project discussion'
        }, follow_redirects=True)
        self.assertEqual(res_invalid.status_code, 200)
        # Verify changes were NOT applied due to invalid phone
        pre_reload = PreRegistration.query.get(pre.id)
        self.assertEqual(pre_reload.visitor_name, 'Incorect Name')

        # 6. Submit valid corrections
        res_valid = self.client.post(f'/student/edit-prereg/{pre.id}', data={
            'visitor_name': 'Ramesh Kumar',
            'visitor_phone': '9811223355',
            'category_id': str(cat.id),
            'relationship': 'Cousin',
            'visit_date': today_str,
            'govt_id_type': 'PAN Card',
            'govt_id_number': 'ABCDE1234F',
            'has_vehicle_choice': 'yes',
            'vehicle_number': 'TS09AB1234',
            'purpose': 'Corrected project discussion'
        }, follow_redirects=True)
        self.assertEqual(res_valid.status_code, 200)

        # Verify DB is updated
        pre_updated = PreRegistration.query.get(pre.id)
        self.assertEqual(pre_updated.visitor_name, 'Ramesh Kumar')
        self.assertEqual(pre_updated.visitor_phone, '9811223355')
        self.assertEqual(pre_updated.govt_id_type, 'PAN Card')
        self.assertEqual(pre_updated.govt_id_number, 'ABCDE1234F')
        self.assertEqual(pre_updated.vehicle_number, 'TS09AB1234')
        self.assertEqual(pre_updated.relationship, 'Cousin')

        # Verify Student Dashboard shows updated info
        res_dash2 = self.client.get('/student/dashboard')
        html_dash2 = res_dash2.data.decode('utf-8')
        self.assertIn('Ramesh Kumar', html_dash2)
        self.assertIn('TS09AB1234', html_dash2)
        self.assertIn('ABCDE1234F', html_dash2)

        # 7. Test Cross-User Access Control: create another student (25MCMC55)
        self.client.get('/logout')
        r_student = Role.query.filter_by(name='STUDENT').first()
        dept = Department.query.first()
        u_other = User(username='25MCMC55', email='25mcmc55@uohyd.ac.in', role_id=r_student.id, is_active=True, approval_status='APPROVED')
        u_other.set_password('Student@555')
        db.session.add(u_other)
        db.session.flush()
        s_other = Student(user_id=u_other.id, college_id_number='25MCMC55', first_name='Other', last_name='Student', department_id=dept.id, degree_program='MCA', batch_year=2025, phone='9876543255')
        db.session.add(s_other)
        db.session.commit()

        self.client.post('/login', data={'username': '25MCMC55', 'password': 'Student@555'}, follow_redirects=True)
        res_unauth_get = self.client.get(f'/student/edit-prereg/{pre.id}', follow_redirects=True)
        self.assertIn('Access Denied', res_unauth_get.data.decode('utf-8'))
        res_unauth_post = self.client.post(f'/student/edit-prereg/{pre.id}', data={'visitor_name': 'Hacked Name'}, follow_redirects=True)
        self.assertIn('Access Denied', res_unauth_post.data.decode('utf-8'))
        self.assertEqual(PreRegistration.query.get(pre.id).visitor_name, 'Ramesh Kumar')

        # 8. Guard verifies and checks in visitor
        self.client.get('/logout')
        r_guard = Role.query.filter_by(name='GUARD').first()
        guard = User.query.filter_by(username='guard1').first()
        if not guard:
            guard = User(username='guard1', email='guard1@uohyd.ac.in', role_id=r_guard.id, is_active=True, approval_status='APPROVED')
            guard.set_password('Guard@123')
            db.session.add(guard)
            db.session.commit()
        res_guard_login = self.client.post('/login', data={'username': 'guard1', 'password': 'Guard@123'}, follow_redirects=True)
        self.assertEqual(res_guard_login.status_code, 200)

        res_checkin = self.client.post(f'/guard/checkin-prereg/{pre.id}', follow_redirects=True)
        self.assertEqual(res_checkin.status_code, 200)

        pre_checked_in = PreRegistration.query.get(pre.id)
        self.assertEqual(pre_checked_in.status, 'CHECKED_IN')
        self.assertIsNotNone(AccessLog.query.filter_by(pre_registration_id=pre.id).first())

        # 9. Original Student logs back in and attempts to edit verified pre-registration
        self.client.get('/logout')
        self.client.post('/login', data={'username': '25MCMC27', 'password': 'Student@123'}, follow_redirects=True)

        # GET should be blocked and redirected to dashboard with lock warning
        res_locked_get = self.client.get(f'/student/edit-prereg/{pre.id}', follow_redirects=True)
        html_locked_get = res_locked_get.data.decode('utf-8')
        self.assertIn('locked', html_locked_get.lower())
        self.assertIn('verified', html_locked_get.lower())

        # POST should be rejected
        res_locked_post = self.client.post(f'/student/edit-prereg/{pre.id}', data={
            'visitor_name': 'Attempted Post Verification Edit',
            'visitor_phone': '9811223355',
            'category_id': str(cat.id),
            'visit_date': today_str,
            'purpose': 'Should not change'
        }, follow_redirects=True)
        html_locked_post = res_locked_post.data.decode('utf-8')
        self.assertIn('locked', html_locked_post.lower())

        # Verify DB was NOT changed
        self.assertEqual(PreRegistration.query.get(pre.id).visitor_name, 'Ramesh Kumar')

        # Check Dashboard displays locked badge in table and in modal
        res_dash_locked = self.client.get('/student/dashboard')
        html_dash_locked = res_dash_locked.data.decode('utf-8')
        self.assertIn('Locked (Verified)', html_dash_locked)
        self.assertIn('Locked — Verified by Guard', html_dash_locked)

        # 10. Verify Faculty portal edit & lock flow
        self.client.get('/logout')
        self.client.post('/login', data={'username': 'UOH-FAC-101', 'password': 'Faculty@123'}, follow_redirects=True)

        res_fac_create = self.client.post('/faculty/pre-register', data={
            'visitor_name': 'Prof. Initial Guest',
            'visitor_phone': '9777112233',
            'category_id': str(cat.id),
            'relationship': 'Academic Collaborator',
            'visit_date': today_str,
            'purpose': 'Guest Lecture'
        }, follow_redirects=True)
        self.assertEqual(res_fac_create.status_code, 200)

        pre_fac = PreRegistration.query.filter_by(visitor_phone='9777112233').first()
        self.assertIsNotNone(pre_fac)

        # Faculty edits guest before guard verification
        res_fac_edit = self.client.post(f'/faculty/edit-prereg/{pre_fac.id}', data={
            'visitor_name': 'Prof. Johnathan Doe',
            'visitor_phone': '9777112244',
            'category_id': str(cat.id),
            'relationship': 'Distinguished Speaker',
            'visit_date': today_str,
            'govt_id_type': 'Passport',
            'govt_id_number': 'P12345678',
            'has_vehicle_choice': 'yes',
            'vehicle_number': 'TS09ZZ8888',
            'purpose': 'Keynote Address on AI'
        }, follow_redirects=True)
        self.assertEqual(res_fac_edit.status_code, 200)

        pre_fac_updated = PreRegistration.query.get(pre_fac.id)
        self.assertEqual(pre_fac_updated.visitor_name, 'Prof. Johnathan Doe')
        self.assertEqual(pre_fac_updated.vehicle_number, 'TS09ZZ8888')

        # Guard checks in faculty guest
        self.client.get('/logout')
        self.client.post('/login', data={'username': 'guard1', 'password': 'Guard@123'}, follow_redirects=True)
        res_fac_checkin = self.client.post(f'/guard/checkin-prereg/{pre_fac.id}', follow_redirects=True)
        self.assertEqual(res_fac_checkin.status_code, 200)

        # Faculty tries to edit after checkin
        self.client.get('/logout')
        self.client.post('/login', data={'username': 'UOH-FAC-101', 'password': 'Faculty@123'}, follow_redirects=True)
        res_fac_locked = self.client.get(f'/faculty/edit-prereg/{pre_fac.id}', follow_redirects=True)
        self.assertIn('locked', res_fac_locked.data.decode('utf-8').lower())

        res_fac_dash = self.client.get('/faculty/dashboard')
        self.assertIn('Locked (Verified)', res_fac_dash.data.decode('utf-8'))
        self.assertIn('Locked — Verified by Guard', res_fac_dash.data.decode('utf-8'))

    def test_walkin_visitor_guard_filled_details_viewable_by_host_user_on_dashboard_row_click(self):
        """
        Tests that when a person comes through walk-in registration, all information
        filled by the security guard is viewable by the host user (student/faculty) by clicking
        the row in their Permitted Visitor History table.
        """
        gate = Gate.query.filter_by(is_active=True).first()
        r_guard = Role.query.filter_by(name='GUARD').first()
        guard = User.query.filter_by(username='guard1').first()
        if not guard:
            guard = User(username='guard1', email='guard1@uohyd.ac.in', role_id=r_guard.id, is_active=True, approval_status='APPROVED')
            guard.set_password('Guard@123')
            db.session.add(guard)
            db.session.commit()

        # 1. Login as Guard
        self.client.get('/logout')
        res_g_login = self.client.post('/login', data={'username': 'guard1', 'password': 'Guard@123'}, follow_redirects=True)
        self.assertEqual(res_g_login.status_code, 200)

        # 2. Register Walk-In Visitor for host student 25MCMC27
        sample_img = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='
        res_walkin = self.client.post('/guard/register-visitor', data={
            'full_name': 'Rohan Verma',
            'phone': '9876500112',
            'address': 'Plot 42, Jubilee Hills, Hyderabad',
            'govt_id_type': 'Aadhaar Card',
            'govt_id_number': '4455-6677-8899',
            'vehicle_number': 'TS09AB7777',
            'person_type': 'VISITOR',
            'purpose': 'Personal project mentorship',
            'host_college_id': '25MCMC27',
            'photo_url': sample_img,
            'vehicle_photo_data': sample_img,
            'gate_id': str(gate.id)
        }, follow_redirects=True)
        self.assertEqual(res_walkin.status_code, 200)

        # 3. Verify AccessLog created for visitor
        log = AccessLog.query.filter_by(status='INSIDE').order_by(AccessLog.entry_time.desc()).first()
        self.assertIsNotNone(log)
        self.assertEqual(log.visitor.full_name, 'Rohan Verma')
        self.assertEqual(log.host_user.username, '25MCMC27')

        # 4. Login as Host Student (Aarav Sharma - 25MCMC27)
        self.client.get('/logout')
        res_s_login = self.client.post('/login', data={'username': '25MCMC27', 'password': 'Student@123'}, follow_redirects=True)
        self.assertEqual(res_s_login.status_code, 200)

        # 5. Open Student Dashboard and inspect Permitted Visitor History
        res_dash = self.client.get('/student/dashboard')
        self.assertEqual(res_dash.status_code, 200)
        html_dash = res_dash.data.decode('utf-8')

        # Check table row and click target
        self.assertIn('Rohan Verma', html_dash)
        self.assertIn('Walk-In Gate Entry', html_dash)
        self.assertIn(f'data-bs-target="#visitorLogModal{log.id}"', html_dash)
        self.assertIn('Click row to see guard details', html_dash)

        # Check modal contents contains all info filled by guard
        self.assertIn(f'id="visitorLogModal{log.id}"', html_dash)
        self.assertIn('Walk-In Gate Registration (Filled by Guard)', html_dash)
        self.assertIn('9876500112', html_dash)
        self.assertIn('Plot 42, Jubilee Hills, Hyderabad', html_dash)
        self.assertIn('Aadhaar Card', html_dash)
        self.assertIn('4455-6677-8899', html_dash)
        self.assertIn('TS09AB7777', html_dash)
        self.assertIn('Personal project mentorship', html_dash)
        self.assertIn('Information Filled by Guard', html_dash)
        self.assertIn('Gate &amp; Security Guard Info', html_dash)
        self.assertIn('STILL INSIDE CAMPUS', html_dash)

        # 6. Guard logs exit
        self.client.get('/logout')
        self.client.post('/login', data={'username': 'guard1', 'password': 'Guard@123'}, follow_redirects=True)
        res_exit = self.client.post(f'/guard/record-exit/{log.id}', data={'exit_gate_id': str(gate.id)}, follow_redirects=True)
        self.assertEqual(res_exit.status_code, 200)

        # 7. Student checks dashboard again after visitor has exited
        self.client.get('/logout')
        self.client.post('/login', data={'username': '25MCMC27', 'password': 'Student@123'}, follow_redirects=True)
        res_dash_after = self.client.get('/student/dashboard')
        html_dash_after = res_dash_after.data.decode('utf-8')
        self.assertIn('EXITED CAMPUS', html_dash_after)
        self.assertIn('Visit Duration', html_dash_after)

    def test_registration_direct_to_admin_approval_without_otp(self):
        """Verifies new user registration does not require OTP and forwards directly to Admin approval in PENDING state."""
        dept = Department.query.first()
        r_admin = Role.query.filter_by(name='ADMIN').first()
        admin_user = User(username='admin', email='admin@uohyd.ac.in', role_id=r_admin.id, is_active=True, approval_status='APPROVED')
        admin_user.set_password('Admin@123')
        db.session.add(admin_user)
        db.session.commit()

        # 1. Submit new Student registration -> redirects directly to /login without OTP
        res_reg = self.client.post('/register', data={
            'role_type': 'STUDENT',
            'college_id': '25MCMC77',
            'first_name': 'Priya',
            'last_name': 'Rao',
            'email': '25mcmc77@uohyd.ac.in',
            'phone': '9112233445',
            'department_id': str(dept.id),
            'degree_program': 'MCA',
            'batch_year': '2025',
            'password': 'Password@123',
            'confirm_password': 'Password@123',
        }, follow_redirects=False)
        self.assertEqual(res_reg.status_code, 302)
        self.assertIn('/login', res_reg.headers['Location'])

        # User exists directly as PENDING (forwarded to Admin)
        new_u = User.query.filter_by(username='25MCMC77').first()
        self.assertIsNotNone(new_u)
        self.assertEqual(new_u.approval_status, 'PENDING')
        self.assertFalse(new_u.is_active)
        self.assertTrue(new_u.email_verified)

        # Confirm NO registration OTP was created for this user
        self.assertIsNone(LAST_TEST_OTP.get((new_u.id, 'REGISTRATION')))

        # 2. Attempting to log in before approval informs user that account is PENDING
        res_early_login = self.client.post('/login', data={'username': '25MCMC77', 'password': 'Password@123'}, follow_redirects=True)
        self.assertIn(b'Your account is PENDING approval', res_early_login.data)

        # 3. Admin sees 25MCMC77 directly in /admin/users and Pending Approvals
        self.client.post('/login', data={'username': 'admin', 'password': 'Admin@123'}, follow_redirects=True)
        res_adm_users = self.client.get('/admin/users')
        self.assertIn(b'25MCMC77', res_adm_users.data)
        res_adm_pending = self.client.get('/admin/users?status=PENDING')
        self.assertIn(b'25MCMC77', res_adm_pending.data)
        self.assertEqual(User.query.filter_by(approval_status='PENDING').count(), 1)

        # 4. Admin approves the user
        res_approve = self.client.post('/admin/users', data={'action': 'approve', 'user_id': str(new_u.id)}, follow_redirects=True)
        self.assertEqual(res_approve.status_code, 200)
        self.assertTrue(db.session.get(User, new_u.id).is_active)
        self.assertEqual(db.session.get(User, new_u.id).approval_status, 'APPROVED')
        self.client.get('/logout')

        # 5. User can now log in successfully
        res_login_ok = self.client.post('/login', data={'username': '25MCMC77', 'password': 'Password@123'}, follow_redirects=True)
        self.assertEqual(res_login_ok.status_code, 200)
        self.assertIn(b'Welcome back, 25MCMC77', res_login_ok.data)

    def test_forgot_password_email_otp_and_reset_flow(self):
        """Approved active users can reset their password via Email OTP using ID or email; OTP is single-use and expires."""
        # 1. Login page includes Forgot Password link
        res_login_get = self.client.get('/login')
        self.assertEqual(res_login_get.status_code, 200)
        self.assertIn(b'Forgot Password?', res_login_get.data)
        self.assertIn(b'/forgot-password', res_login_get.data)

        # 2. Unknown identifier is rejected
        res_unknown = self.client.post('/forgot-password', data={'identifier': 'NONEXISTENT99'}, follow_redirects=True)
        self.assertIn(b'No registered CampusShield account found', res_unknown.data)

        # 3. Inactive / pending user cannot reset password
        res_inactive = self.client.post('/forgot-password', data={'identifier': '25MCMC99'}, follow_redirects=True)
        self.assertIn(b'inactive or rejected', res_inactive.data)

        # 4. Active approved student (25MCMC27) requests password reset by Email
        res_req = self.client.post('/forgot-password', data={'identifier': '25mcmc27@uohyd.ac.in'}, follow_redirects=False)
        self.assertEqual(res_req.status_code, 302)
        self.assertIn('/reset-password', res_req.headers['Location'])

        u_aarav = User.query.filter_by(username='25MCMC27').first()
        reset_otp = LAST_TEST_OTP.get((u_aarav.id, 'PASSWORD_RESET'))
        self.assertTrue(reset_otp and len(reset_otp) == 6 and reset_otp.isdigit())
        res_reset_page = self.client.get('/reset-password')
        self.assertEqual(res_reset_page.status_code, 200)
        self.assertNotIn(reset_otp.encode(), res_reset_page.data)

        # 5. Mismatched passwords are rejected without consuming OTP
        res_mismatch = self.client.post('/reset-password', data={
            'otp_code': reset_otp,
            'new_password': 'NewPassword@123',
            'confirm_password': 'DifferentPassword@123'
        }, follow_redirects=True)
        self.assertIn(b'do not match', res_mismatch.data)

        # 6. Wrong OTP is rejected
        wrong_otp = '999999' if reset_otp != '999999' else '888888'
        res_wrong_otp = self.client.post('/reset-password', data={
            'otp_code': wrong_otp,
            'new_password': 'NewPassword@123',
            'confirm_password': 'NewPassword@123'
        }, follow_redirects=True)
        self.assertIn(b'Incorrect OTP', res_wrong_otp.data)

        # 7. Valid OTP updates password and redirects to login
        res_reset = self.client.post('/reset-password', data={
            'otp_code': reset_otp,
            'new_password': 'NewPassword@456',
            'confirm_password': 'NewPassword@456'
        }, follow_redirects=True)
        self.assertEqual(res_reset.status_code, 200)
        self.assertIn(b'Password updated successfully', res_reset.data)

        # 8. Old password fails; new password logs in cleanly
        res_old_pw = self.client.post('/login', data={'username': '25MCMC27', 'password': 'Student@123'}, follow_redirects=True)
        self.assertIn(b'Invalid College ID / Username or Password', res_old_pw.data)

        res_new_pw = self.client.post('/login', data={'username': '25MCMC27', 'password': 'NewPassword@456'}, follow_redirects=True)
        self.assertEqual(res_new_pw.status_code, 200)
        self.assertIn(b'Welcome back, 25MCMC27', res_new_pw.data)

        # 9. Verify expired OTP is strictly rejected
        self.client.get('/logout')
        self.client.post('/forgot-password', data={'identifier': '25MCMC27'}, follow_redirects=True)
        exp_otp = LAST_TEST_OTP.get((u_aarav.id, 'PASSWORD_RESET'))
        latest_rec = EmailOTP.query.filter_by(user_id=u_aarav.id, purpose='PASSWORD_RESET', is_used=False).order_by(EmailOTP.created_at.desc()).first()
        latest_rec.expires_at = datetime.utcnow() - timedelta(minutes=1)
        db.session.commit()

        res_expired = self.client.post('/reset-password', data={
            'otp_code': exp_otp,
            'new_password': 'AnotherPassword@789',
            'confirm_password': 'AnotherPassword@789'
        }, follow_redirects=True)
        self.assertIn(b'OTP has expired', res_expired.data)

    def test_student_pre_registration_allowed_categories_only(self):
        """Verifies student pre-registration form strictly limits categories to Parent/Guardian, Guest, Courier, and Food Delivery."""
        self.client.post('/login', data={'username': '25MCMC27', 'password': 'Student@123'}, follow_redirects=True)
        today_str = datetime.now().date().strftime('%Y-%m-%d')

        # 1. GET form only includes the 4 authorized categories
        res_get = self.client.get('/student/pre-register')
        self.assertEqual(res_get.status_code, 200)
        html = res_get.data.decode('utf-8')

        # Must include the 4 allowed categories
        self.assertIn('Parent / Guardian', html)
        self.assertIn('Guest', html)
        self.assertIn('Delivery - Courier', html)
        self.assertIn('Delivery - Food', html)

        # Must NOT include other categories in student select options
        self.assertNotIn('Official Visitor', html)
        self.assertNotIn('Vendor / Supplier', html)
        self.assertNotIn('Temp Worker - Electrician', html)
        self.assertNotIn('Temp Worker - Plumber', html)
        self.assertNotIn('Temp Worker - Maintenance', html)
        self.assertNotIn('Service Provider', html)

        # 2. Attempting to submit disallowed category (Official Visitor) -> rejected
        official_cat = VisitorCategory.query.filter_by(name='Official Visitor').first()
        self.assertIsNotNone(official_cat)

        res_disallowed = self.client.post('/student/pre-register', data={
            'visitor_name': 'Official Dignitary',
            'visitor_phone': '9555666777',
            'category_id': str(official_cat.id),
            'relationship': 'Official Guest',
            'purpose': 'Campus Inspection',
            'visit_date': today_str,
        }, follow_redirects=True)
        self.assertIn(b'Students may only pre-register', res_disallowed.data)
        self.assertIsNone(PreRegistration.query.filter_by(visitor_phone='9555666777').first())

        # 3. Submitting allowed category (Delivery - Food) -> accepted
        food_cat = VisitorCategory.query.filter_by(name='Delivery - Food').first()
        self.assertIsNotNone(food_cat)

        res_food = self.client.post('/student/pre-register', data={
            'visitor_name': 'Swiggy Delivery Partner',
            'visitor_phone': '9888777666',
            'category_id': str(food_cat.id),
            'relationship': 'Swiggy Delivery',
            'purpose': 'Hostel Dinner Delivery',
            'visit_date': today_str,
            'has_vehicle_choice': 'yes',
            'vehicle_number': 'TS09EF1234'
        }, follow_redirects=True)
        self.assertIn(b'Visitor Pre-registration created successfully', res_food.data)
        pre_food = PreRegistration.query.filter_by(visitor_phone='9888777666').first()
        self.assertIsNotNone(pre_food)
        self.assertEqual(pre_food.category_id, food_cat.id)

        # 4. Attempting to edit to a disallowed category via service -> rejected
        ok, msg = update_user_pre_registration(
            pre_food.id,
            User.query.filter_by(username='25MCMC27').first(),
            {
                'visitor_name': 'Swiggy Delivery Partner',
                'visitor_phone': '9888777666',
                'category_id': str(official_cat.id),
                'visit_date': today_str,
                'purpose': 'Changed to official'
            }
        )
        self.assertFalse(ok)
        self.assertIn('Students may only select', msg)

    def test_faculty_pre_registration_category_restrictions(self):
        """Verifies faculty pre-registration only includes Parent/Guardian, Guest, Official Visitor, Courier, Food Delivery, and rejects other categories."""
        self.client.post('/login', data={'username': 'UOH-FAC-101', 'password': 'Faculty@123'}, follow_redirects=True)
        today_str = datetime.now().date().strftime('%Y-%m-%d')

        # 1. GET form includes the 5 authorized categories (including Official Visitor)
        res_get = self.client.get('/faculty/pre-register')
        self.assertEqual(res_get.status_code, 200)
        html = res_get.data.decode('utf-8')

        # Must include the 5 allowed categories
        self.assertIn('Parent / Guardian', html)
        self.assertIn('Guest', html)
        self.assertIn('Official Visitor', html)
        self.assertIn('Delivery - Courier', html)
        self.assertIn('Delivery - Food', html)

        # Must NOT include contractor / vendor / temp worker categories
        self.assertNotIn('Vendor / Supplier', html)
        self.assertNotIn('Temp Worker - Electrician', html)
        self.assertNotIn('Temp Worker - Plumber', html)
        self.assertNotIn('Temp Worker - Maintenance', html)
        self.assertNotIn('Service Provider', html)

        # 2. Submitting Official Visitor -> accepted successfully
        official_cat = VisitorCategory.query.filter_by(name='Official Visitor').first()
        self.assertIsNotNone(official_cat)

        res_official = self.client.post('/faculty/pre-register', data={
            'visitor_name': 'Prof. N. K. Sharma',
            'visitor_phone': '9444333222',
            'category_id': str(official_cat.id),
            'relationship': 'External Examiner',
            'purpose': 'Ph.D Viva-Voce Examination',
            'visit_date': today_str,
            'has_vehicle_choice': 'no'
        }, follow_redirects=True)
        self.assertIn(b'Guest pre-registration submitted', res_official.data)
        pre_official = PreRegistration.query.filter_by(visitor_phone='9444333222').first()
        self.assertIsNotNone(pre_official)
        self.assertEqual(pre_official.category_id, official_cat.id)

        # 3. Attempting to submit disallowed category (Temp Worker - Electrician) -> rejected
        worker_cat = VisitorCategory.query.filter_by(name='Temp Worker - Electrician').first()
        self.assertIsNotNone(worker_cat)

        res_disallowed = self.client.post('/faculty/pre-register', data={
            'visitor_name': 'Contract Electrician',
            'visitor_phone': '9777666555',
            'category_id': str(worker_cat.id),
            'relationship': 'Contractor',
            'purpose': 'Wiring repair in department',
            'visit_date': today_str,
        }, follow_redirects=True)
        self.assertIn(b'Faculty may only pre-register Parents/Guardians, Guests, Official Visitors', res_disallowed.data)
        self.assertIsNone(PreRegistration.query.filter_by(visitor_phone='9777666555').first())

        # 4. Attempting to edit to a disallowed category via service -> rejected
        ok, msg = update_user_pre_registration(
            pre_official.id,
            User.query.filter_by(username='UOH-FAC-101').first(),
            {
                'visitor_name': 'Prof. N. K. Sharma',
                'visitor_phone': '9444333222',
                'category_id': str(worker_cat.id),
                'visit_date': today_str,
                'purpose': 'Attempted change to worker'
            }
        )
        self.assertFalse(ok)
        self.assertIn('Faculty may only select', msg)

    def test_admin_delete_user_account_permanently_and_safely(self):
        """Verifies an admin can permanently delete a user account, preserving gate access logs and allowing re-registration."""
        dept = Department.query.first()
        gate = Gate.query.first()
        r_student = Role.query.filter_by(name='STUDENT').first()
        r_admin = Role.query.filter_by(name='ADMIN').first()

        admin_user = User(username='superadmin', email='superadmin@uohyd.ac.in', role_id=r_admin.id, is_active=True, approval_status='APPROVED')
        admin_user.set_password('Admin@123')
        db.session.add(admin_user)

        # Create a user to delete (25MCMC88)
        u_delete = User(username='25MCMC88', email='25mcmc88@uohyd.ac.in', role_id=r_student.id, is_active=True, approval_status='APPROVED')
        u_delete.set_password('Password@123')
        db.session.add(u_delete)
        db.session.flush()

        s_delete = Student(
            user_id=u_delete.id,
            college_id_number='25MCMC88',
            first_name='Dev',
            last_name='Kumar',
            department_id=dept.id,
            degree_program='MCA',
            batch_year=2025,
            phone='9000112233'
        )
        db.session.add(s_delete)
        db.session.flush()

        # Create linked AccessLog and PreRegistration
        cat = VisitorCategory.query.first()
        pr = PreRegistration(
            reference_code='PR-DEL001',
            created_by_user_id=u_delete.id,
            visitor_name='Relative of Dev',
            visitor_phone='9000112244',
            category_id=cat.id,
            purpose='Family Visit',
            visit_date=datetime.now().date(),
            status='CHECKED_IN'
        )
        db.session.add(pr)
        db.session.flush()

        log_entry = AccessLog(
            access_id_code='LOG-DEL999',
            person_type='STUDENT',
            student_id=s_delete.id,
            host_user_id=u_delete.id,
            pre_registration_id=pr.id,
            gate_id=gate.id,
            status='INSIDE',
            verification_method='COLLEGE_ID_LOOKUP'
        )
        db.session.add(log_entry)
        db.session.commit()

        # 1. Admin logs in
        self.client.post('/login', data={'username': 'superadmin', 'password': 'Admin@123'}, follow_redirects=True)

        # 2. Admin cannot delete their own account
        res_self_del = self.client.post('/admin/users', data={'action': 'delete_user', 'user_id': str(admin_user.id)}, follow_redirects=True)
        self.assertIn(b'cannot delete your own logged-in administrator account', res_self_del.data)
        self.assertIsNotNone(db.session.get(User, admin_user.id))

        # 3. Admin deletes 25MCMC88
        res_del = self.client.post('/admin/users', data={'action': 'delete_user', 'user_id': str(u_delete.id)}, follow_redirects=True)
        self.assertEqual(res_del.status_code, 200)
        self.assertIn(b'permanently deleted from the system', res_del.data)

        # 4. Verify user and student profile are removed from DB
        self.assertIsNone(User.query.filter_by(username='25MCMC88').first())
        self.assertIsNone(Student.query.filter_by(college_id_number='25MCMC88').first())

        # 5. Verify historical AccessLog is preserved with foreign keys cleanly unlinked
        preserved_log = AccessLog.query.filter_by(access_id_code='LOG-DEL999').first()
        self.assertIsNotNone(preserved_log)
        self.assertIsNone(preserved_log.student_id)
        self.assertIsNone(preserved_log.host_user_id)
        self.assertIsNone(preserved_log.pre_registration_id)

        # 6. Verify that the deleted College ID and Email can now be freely re-registered!
        self.client.get('/logout')
        res_rereg = self.client.post('/register', data={
            'role_type': 'STUDENT',
            'college_id': '25MCMC88',
            'first_name': 'NewDev',
            'last_name': 'Kumar',
            'email': '25mcmc88@uohyd.ac.in',
            'phone': '9000112255',
            'department_id': str(dept.id),
            'degree_program': 'MCA',
            'batch_year': '2025',
            'password': 'Password@123',
            'confirm_password': 'Password@123',
        }, follow_redirects=True)
        self.assertEqual(res_rereg.status_code, 200)
        self.assertIn(b'Registration request submitted successfully', res_rereg.data)
        new_dev = User.query.filter_by(username='25MCMC88').first()
        self.assertIsNotNone(new_dev)
        self.assertEqual(new_dev.approval_status, 'PENDING')

    def test_admin_update_user_details_and_profile(self):
        """Verifies an administrator can edit any user's credentials, personal profile, role, approval status, and reset password with validation."""
        r_admin = Role.query.filter_by(name='ADMIN').first()
        r_student = Role.query.filter_by(name='STUDENT').first()
        r_faculty = Role.query.filter_by(name='FACULTY').first()

        admin_user = User.query.filter_by(username='superadmin').first()
        if not admin_user:
            admin_user = User(username='superadmin', email='superadmin@uohyd.ac.in', role_id=r_admin.id, is_active=True, approval_status='APPROVED')
            admin_user.set_password('Admin@123')
            db.session.add(admin_user)
            db.session.commit()

        dept1 = Department.query.first() or Department(name='School of Computer Sciences', code='SCIS')
        dept2 = Department.query.filter(Department.id != dept1.id).first()
        if not dept2:
            dept2 = Department(name='Department of Mathematics', code='MATH')
            db.session.add(dept2)
        hostel1 = Hostel.query.first() or Hostel(name='Men Hostel J', capacity=200)
        hostel2 = Hostel.query.filter(Hostel.id != hostel1.id).first()
        if not hostel2:
            hostel2 = Hostel(name='Ladies Hostel D', capacity=150)
            db.session.add(hostel2)
        db.session.commit()

        # Create target student user
        u_student = User(
            username='25MCMC77',
            email='student77@uohyd.ac.in',
            role_id=r_student.id,
            is_active=True,
            approval_status='APPROVED'
        )
        u_student.set_password('OldPassword@123')
        db.session.add(u_student)
        db.session.flush()

        s_profile = Student(
            user_id=u_student.id,
            first_name='Aarav',
            last_name='Sharma',
            college_id_number='25MCMC77',
            phone='9876543277',
            department_id=dept1.id,
            degree_program='MCA',
            batch_year=2025,
            hostel_id=hostel1.id,
            room_number='101'
        )
        db.session.add(s_profile)
        db.session.commit()

        # Existing user for duplicate conflict checks (from setUp)
        u_other = User.query.filter_by(username='25MCMC99').first()

        # 1. Admin logs in
        self.client.post('/login', data={'username': 'superadmin', 'password': 'Admin@123'}, follow_redirects=True)

        # 2. Admin successfully updates student user credentials and profile
        res_update = self.client.post('/admin/users', data={
            'action': 'update_user',
            'user_id': str(u_student.id),
            'username': '25MCMC77_NEW',
            'email': 'student77_new@uohyd.ac.in',
            'first_name': 'AaravUpdated',
            'last_name': 'SharmaUpdated',
            'phone': '9876543219',
            'department_id': str(dept2.id),
            'degree_program': 'Master of Science (M.Sc)',
            'batch_year': '2026',
            'hostel_id': str(hostel2.id),
            'room_number': '404-A',
            'approval_status': 'APPROVED',
            'is_active': '1',
            'role_id': str(r_student.id),
            'new_password': 'NewPassword@999'
        }, follow_redirects=True)

        self.assertEqual(res_update.status_code, 200)
        self.assertIn(b'updated successfully', res_update.data)

        # 3. Verify in database
        updated_user = db.session.get(User, u_student.id)
        self.assertEqual(updated_user.username, '25MCMC77_NEW')
        self.assertEqual(updated_user.email, 'student77_new@uohyd.ac.in')
        self.assertEqual(updated_user.student_profile.first_name, 'AaravUpdated')
        self.assertEqual(updated_user.student_profile.last_name, 'SharmaUpdated')
        self.assertEqual(updated_user.student_profile.college_id_number, '25MCMC77_NEW')
        self.assertEqual(updated_user.student_profile.phone, '9876543219')
        self.assertEqual(updated_user.student_profile.department_id, dept2.id)
        self.assertEqual(updated_user.student_profile.degree_program, 'Master of Science (M.Sc)')
        self.assertEqual(updated_user.student_profile.batch_year, 2026)
        self.assertEqual(updated_user.student_profile.hostel_id, hostel2.id)
        self.assertEqual(updated_user.student_profile.room_number, '404-A')
        self.assertTrue(updated_user.check_password('NewPassword@999'))

        # 4. Verify login with updated credentials succeeds
        self.client.get('/logout')
        res_login_new = self.client.post('/login', data={'username': '25MCMC77_NEW', 'password': 'NewPassword@999'}, follow_redirects=True)
        self.assertEqual(res_login_new.status_code, 200)
        self.assertIn(b'AaravUpdated', res_login_new.data)
        self.client.get('/logout')

        # 5. Log back in as admin and verify validation rules
        self.client.post('/login', data={'username': 'superadmin', 'password': 'Admin@123'}, follow_redirects=True)

        # 5a. Conflict on duplicate email
        res_dup_email = self.client.post('/admin/users', data={
            'action': 'update_user',
            'user_id': str(u_student.id),
            'username': '25MCMC77_NEW',
            'email': '25mcmc99@uohyd.ac.in',  # already taken by u_other
            'first_name': 'Aarav',
            'phone': '9876543219',
        }, follow_redirects=True)
        self.assertIn(b'already in use by user', res_dup_email.data)

        # 5b. Conflict on duplicate phone
        res_dup_phone = self.client.post('/admin/users', data={
            'action': 'update_user',
            'user_id': str(u_student.id),
            'username': '25MCMC77_NEW',
            'email': 'student77_new@uohyd.ac.in',
            'first_name': 'Aarav',
            'phone': '9876543299',  # already registered to u_other
        }, follow_redirects=True)
        self.assertIn(b'already registered in the system', res_dup_phone.data)

        # 5c. Invalid phone format (not 10 digits)
        res_bad_phone = self.client.post('/admin/users', data={
            'action': 'update_user',
            'user_id': str(u_student.id),
            'username': '25MCMC77_NEW',
            'email': 'student77_new@uohyd.ac.in',
            'first_name': 'Aarav',
            'phone': '12345',  # invalid
        }, follow_redirects=True)
        self.assertIn(b'Only 10 numeric digits', res_bad_phone.data)

        # 5d. Self-protection for logged-in admin
        res_self_protect = self.client.post('/admin/users', data={
            'action': 'update_user',
            'user_id': str(admin_user.id),
            'username': 'superadmin',
            'email': 'superadmin@uohyd.ac.in',
            'first_name': 'Super',
            'phone': '9999999999',
            'role_id': str(r_student.id),  # attempting self-demotion
            'is_active': '0',              # attempting self-deactivation
        }, follow_redirects=True)
        db.session.refresh(admin_user)
        self.assertEqual(admin_user.role_id, r_admin.id)
        self.assertTrue(admin_user.is_active)

    def test_user_cannot_update_photo_only_admin_can_change(self):
        """Verifies that registered users (student/faculty) cannot update their photo, and only admin has permission."""
        # 1. Registered Student logs in
        self.client.post('/login', data={'username': '25MCMC27', 'password': 'Student@123'}, follow_redirects=True)
        student_user = User.query.filter_by(username='25MCMC27').first()
        initial_photo = student_user.student_profile.photo_url

        # 2. Student views profile - photo is locked and update modal is omitted
        res_profile = self.client.get('/profile')
        self.assertEqual(res_profile.status_code, 200)
        self.assertIn(b'Photo Locked (Official ID)', res_profile.data)
        self.assertIn(b'Identity Verification Policy', res_profile.data)
        self.assertNotIn(b'id="updatePhotoModal"', res_profile.data)

        # 3. Student attempts to post photo update -> rejected by security check
        res_post_photo = self.client.post('/profile', data={
            'photo_url': 'https://example.com/hacked_student.jpg'
        }, follow_redirects=True)
        self.assertIn(b'Registered users cannot update their identification photograph', res_post_photo.data)
        db.session.refresh(student_user.student_profile)
        self.assertEqual(student_user.student_profile.photo_url, initial_photo)

        # 3.1 Student also cannot update their phone number -> rejected by security policy
        initial_phone = student_user.student_profile.phone
        res_post_phone = self.client.post('/profile', data={
            'phone': '9876543210'
        }, follow_redirects=True)
        self.assertIn(b'Registered users cannot update their phone number', res_post_phone.data)
        db.session.refresh(student_user.student_profile)
        self.assertEqual(student_user.student_profile.phone, initial_phone)

        self.client.get('/logout')

        # 4. Admin logs in
        r_admin = Role.query.filter_by(name='ADMIN').first()
        admin_user = User.query.filter_by(username='superadmin').first()
        if not admin_user:
            admin_user = User(username='superadmin', email='superadmin@uohyd.ac.in', role_id=r_admin.id, is_active=True, approval_status='APPROVED')
            admin_user.set_password('Admin@123')
            db.session.add(admin_user)
            db.session.commit()

        self.client.post('/login', data={'username': 'superadmin', 'password': 'Admin@123'}, follow_redirects=True)

        # 5. Admin updates the student's photo and phone via Admin Users update
        new_official_photo = 'https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?w=400'
        res_admin_update = self.client.post('/admin/users', data={
            'action': 'update_user',
            'user_id': str(student_user.id),
            'username': student_user.username,
            'email': student_user.email,
            'first_name': student_user.student_profile.first_name,
            'phone': '9876543210',
            'new_photo_url': new_official_photo
        }, follow_redirects=True)
        self.assertEqual(res_admin_update.status_code, 200)
        self.assertIn(b'updated successfully', res_admin_update.data)

        # 6. Verify student photo and phone in database has been changed by Admin
        db.session.refresh(student_user.student_profile)
        self.assertEqual(student_user.student_profile.photo_url, new_official_photo)
        self.assertEqual(student_user.student_profile.phone, '9876543210')

    def test_guard_search_visitor_by_passcode_for_exit(self):
        """Tests that security guard can search any visitor by passcode (PR-XXXXXX, LOG-XXXXXX, or phone) directly from dashboard to record exit."""
        r_guard = Role.query.filter_by(name='GUARD').first()
        gate = Gate.query.first()
        cat = VisitorCategory.query.first()
        u_host = User.query.filter_by(username='25MCMC27').first()

        # 1. Create Guard
        u_guard = User(username='UOH-SG-777', email='exitguard777@uohyd.ac.in', role_id=r_guard.id, is_active=True, approval_status='APPROVED')
        u_guard.set_password('Guard@123')
        db.session.add(u_guard)
        db.session.commit()
        sec_guard = SecurityGuard(user_id=u_guard.id, badge_number='UOH-SG-777', first_name='Exit', last_name='Officer', assigned_gate_id=gate.id, phone='9000777777')
        db.session.add(sec_guard)

        # 2. Create Pre-Registration with passcode PR-EXIT-77
        pre = PreRegistration(
            reference_code='PR-EXIT-77',
            visitor_name='Deepak Verma',
            visitor_phone='9811223344',
            created_by_user_id=u_host.id,
            category_id=cat.id,
            visit_date=datetime.utcnow().date(),
            govt_id_type='Aadhaar',
            govt_id_number='AADHAAR9988',
            vehicle_number='TS09EX1234',
            purpose='Project meeting',
            status='PRE_REGISTERED'
        )
        db.session.add(pre)
        db.session.commit()

        # 3. Guard logs in
        self.client.post('/login', data={'username': 'UOH-SG-777', 'password': 'Guard@123'}, follow_redirects=True)

        # 3.1 Check Guard Dashboard renders Option B with Passcode Exit Search
        res_dash = self.client.get('/guard/dashboard')
        self.assertEqual(res_dash.status_code, 200)
        dash_html = res_dash.data.decode('utf-8')
        self.assertIn('SEARCH VISITOR BY PASSCODE FOR EXIT', dash_html)
        self.assertIn('id="guardExitPasscodeInput"', dash_html)
        self.assertIn('action="/guard/exit-by-passcode"', dash_html)

        # 3.2 Search passcode BEFORE check-in -> indicates pre-registered but not checked in yet
        res_pre_exit = self.client.get('/guard/exit-by-passcode?passcode=PR-EXIT-77&partial=1')
        self.assertEqual(res_pre_exit.status_code, 200)
        self.assertIn('NOT CHECKED IN YET', res_pre_exit.data.decode('utf-8'))

        # 4. Check in visitor (enter campus)
        v_data = {
            'full_name': pre.visitor_name,
            'phone': pre.visitor_phone,
            'govt_id_type': pre.govt_id_type,
            'govt_id_number': pre.govt_id_number,
            'vehicle_number': pre.vehicle_number,
            'photo_url': '/static/images/avatars/default_student.png',
            'person_type': 'VISITOR',
            'host_user_id': u_host.id,
            'notes': pre.purpose
        }
        success, active_log = record_visitor_entry(v_data, gate.id, guard_id=sec_guard.id, pre_reg_code=pre.reference_code)
        self.assertTrue(success)
        self.assertEqual(active_log.status, 'INSIDE')

        # 5. Search passcode while visitor is active inside campus -> finds active record with exit action
        res_active_search = self.client.get('/guard/exit-by-passcode?passcode=PR-EXIT-77&partial=1')
        self.assertEqual(res_active_search.status_code, 200)
        active_html = res_active_search.data.decode('utf-8')
        self.assertIn('ACTIVE VISITOR FOUND', active_html)
        self.assertIn('Deepak Verma', active_html)
        self.assertIn('Confirm Exit Now', active_html)
        self.assertIn(f'action="/guard/record-exit/{active_log.id}"', active_html)

        # 5.1 Also test search by Access Log code directly (LOG-XXXXXX)
        res_log_code_search = self.client.get(f'/guard/exit-by-passcode?passcode={active_log.access_id_code}&partial=1')
        self.assertEqual(res_log_code_search.status_code, 200)
        self.assertIn('ACTIVE VISITOR FOUND', res_log_code_search.data.decode('utf-8'))

        # 5.2 Test search by visitor phone number
        res_phone_search = self.client.get(f'/guard/exit-by-passcode?passcode=9811223344&partial=1')
        self.assertEqual(res_phone_search.status_code, 200)
        self.assertIn('Deepak Verma', res_phone_search.data.decode('utf-8'))

        # 6. Security Guard records exit
        res_exit = self.client.post(f'/guard/record-exit/{active_log.id}', data={
            'exit_gate_id': str(gate.id),
            'next': 'dashboard'
        }, follow_redirects=True)
        self.assertEqual(res_exit.status_code, 200)
        self.assertIn(b'Visitor Exit Recorded', res_exit.data)

        # Verify DB state
        db.session.refresh(active_log)
        self.assertEqual(active_log.status, 'EXITED')
        self.assertIsNotNone(active_log.exit_time)
        self.assertEqual(active_log.exit_gate_id, gate.id)

        # 7. Search passcode AFTER visitor has exited -> indicates visitor already exited
        res_post_exit = self.client.get('/guard/exit-by-passcode?passcode=PR-EXIT-77&partial=1')
        self.assertEqual(res_post_exit.status_code, 200)
        post_html = res_post_exit.data.decode('utf-8')
        self.assertIn('VISITOR HAS ALREADY EXITED', post_html)
        self.assertIn('Deepak Verma', post_html)

        # 8. Search unknown passcode -> shows not found
        res_unknown = self.client.get('/guard/exit-by-passcode?passcode=PR-NO-SUCH-CODE&partial=1')
        self.assertEqual(res_unknown.status_code, 200)
        self.assertIn('NO VISITOR RECORD FOUND', res_unknown.data.decode('utf-8'))

if __name__ == '__main__':
    unittest.main()
