import os
import re
import base64
from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app, session
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from app import db
from app.models import User, Role, Student, Faculty, SecurityGuard, Department, Hostel, EmailOTP
from app.services import (
    log_audit, validate_user_phone, create_notification,
    generate_and_send_otp, verify_email_otp, mask_email, is_smtp_configured
)

auth_bp = Blueprint('auth', __name__)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp', 'pdf'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@auth_bp.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.role_name == 'ADMIN':
            return redirect(url_for('admin.dashboard'))
        elif current_user.role_name == 'GUARD':
            return redirect(url_for('guard.dashboard'))
        elif current_user.role_name == 'STUDENT':
            return redirect(url_for('student.dashboard'))
        elif current_user.role_name == 'FACULTY':
            return redirect(url_for('faculty.dashboard'))
    return render_template('auth/login.html')

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('auth.index'))
        
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        
        user = User.query.filter_by(username=username).first()
        if not user or not user.check_password(password):
            flash('Invalid College ID / Username or Password.', 'danger')
            return render_template('auth/login.html')
            
        if user.approval_status == 'EMAIL_UNVERIFIED':
            session['pending_reg_user_id'] = user.id
            flash('Your email address is not verified yet. Please enter the 6-digit OTP sent to your email (or click Resend OTP) to forward your registration to the Admin.', 'warning')
            return redirect(url_for('auth.verify_registration_otp'))

        if user.approval_status == 'PENDING':
            flash('Your account is PENDING approval by the Administrator.', 'warning')
            return render_template('auth/login.html')
            
        if user.approval_status == 'REJECTED':
            msg = f"Your registration request was REJECTED by the Administrator. Reason: {user.rejection_reason or 'Submitted details mismatch'}"
            flash(msg, 'danger')
            return render_template('auth/login.html')

        if not user.is_active:
            flash('Account is inactive. Please contact the administrator.', 'warning')
            return render_template('auth/login.html')
            
        login_user(user, remember=True)
        user.last_login = datetime.utcnow()
        db.session.commit()
        
        log_audit('LOGIN', f"User {user.username} logged in successfully.", user_id=user.id)
        flash(f'Welcome back, {user.username}!', 'success')
        return redirect(url_for('auth.index'))
        
    return render_template('auth/login.html')

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('auth.index'))

    if request.method == 'POST':
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        full_name_raw = request.form.get('full_name', '').strip()
        if not first_name and full_name_raw:
            name_parts = full_name_raw.split(' ', 1)
            first_name = name_parts[0]
            last_name = name_parts[1] if len(name_parts) > 1 else ''
        full_name = f"{first_name} {last_name}".strip()

        college_id = request.form.get('college_id', '').strip().upper()
        email = request.form.get('email', '').strip().lower()
        phone = request.form.get('phone', '')
        role_type = request.form.get('role_type', 'STUDENT').strip()
        dept_id_raw = request.form.get('department_id', '').strip()
        program_or_desig = request.form.get('program_or_designation', '').strip()
        degree_program = request.form.get('degree_program', '').strip() or program_or_desig
        batch_year_raw = request.form.get('batch_year', '').strip()
        hostel_id_raw = request.form.get('hostel_id', '').strip()
        room_number = request.form.get('room_number', '').strip() or None
        designation = request.form.get('designation', '').strip() or program_or_desig
        office_location = request.form.get('office_location', '').strip() or None
        password = request.form.get('password', '').strip()
        confirm_password = request.form.get('confirm_password', '').strip()

        if not first_name:
            flash('First Name is required.', 'danger')
            return redirect(url_for('auth.register'))

        if not dept_id_raw.isdigit() or not Department.query.get(int(dept_id_raw)):
            flash('Please select a valid Department.', 'danger')
            return redirect(url_for('auth.register'))
        dept_id = int(dept_id_raw)

        # 1. Password Confirmation Check
        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return redirect(url_for('auth.register'))

        # 2. Phone Validation: Strictly 10 Digits (no spaces/special chars) & No Duplicates
        phone_err = validate_user_phone(phone)
        if phone_err:
            flash(phone_err, 'danger')
            return redirect(url_for('auth.register'))

        # 3. Role-Specific Validation
        batch_year = datetime.utcnow().year
        hostel_id = None
        if role_type == 'STUDENT':
            # College ID format: 2 numbers + 4 capital letters + 2 numbers (e.g. 25MCMC27)
            if not re.match(r'^\d{2}[A-Z]{4}\d{2}$', college_id):
                flash('Invalid Student College ID format! Must be 2 numbers, 4 capital letters, 2 numbers (e.g. 25MCMC27).', 'danger')
                return redirect(url_for('auth.register'))

            # Student Email format: Must end with @uohyd.ac.in
            if not email.endswith('@uohyd.ac.in'):
                flash('Invalid Student Email domain! Student email address must end with @uohyd.ac.in (e.g. 25mcmc27@uohyd.ac.in).', 'danger')
                return redirect(url_for('auth.register'))

            if not degree_program:
                flash('Degree Program is required for Student registration.', 'danger')
                return redirect(url_for('auth.register'))

            if batch_year_raw:
                if not batch_year_raw.isdigit() or not (2000 <= int(batch_year_raw) <= 2035):
                    flash('Please enter a valid 4-digit Batch Year (e.g. 2025).', 'danger')
                    return redirect(url_for('auth.register'))
                batch_year = int(batch_year_raw)

            if hostel_id_raw:
                if not hostel_id_raw.isdigit() or not Hostel.query.get(int(hostel_id_raw)):
                    flash('Please select a valid Hostel.', 'danger')
                    return redirect(url_for('auth.register'))
                hostel_id = int(hostel_id_raw)
        elif role_type == 'FACULTY':
            if not designation:
                flash('Designation is required for Faculty registration.', 'danger')
                return redirect(url_for('auth.register'))

        # 4. Check Duplicate Username / Email
        existing_user = User.query.filter((User.username == college_id) | (User.email == email)).first()
        if existing_user:
            flash('College ID / Employee ID or Email is already registered in the system.', 'danger')
            return redirect(url_for('auth.register'))

        target_role = Role.query.filter_by(name=role_type).first()
        if not target_role:
            flash('Invalid role selected.', 'danger')
            return redirect(url_for('auth.register'))

        # 5. Process Photo & ID Card Proof Uploads
        photo_url = 'https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=400'
        id_card_proof_url = 'https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=400'

        upload_folder_photos = os.path.join(current_app.root_path, 'static', 'uploads', 'photos')
        upload_folder_cards = os.path.join(current_app.root_path, 'static', 'uploads', 'id_cards')
        os.makedirs(upload_folder_photos, exist_ok=True)
        os.makedirs(upload_folder_cards, exist_ok=True)

        photo_camera_data = request.form.get('photo_camera_data', '').strip()
        if photo_camera_data and photo_camera_data.startswith('data:image'):
            try:
                header, encoded = photo_camera_data.split(',', 1)
                file_bytes = base64.b64decode(encoded)
                fname = f"photo_{college_id}_cam.jpg"
                fpath = os.path.join(upload_folder_photos, fname)
                with open(fpath, 'wb') as f:
                    f.write(file_bytes)
                photo_url = url_for('static', filename=f'uploads/photos/{fname}')
            except Exception as e:
                current_app.logger.error(f"Error saving camera photo: {e}")

        if 'photo' in request.files and request.files['photo'].filename != '':
            photo_file = request.files['photo']
            if photo_file and allowed_file(photo_file.filename):
                fname = f"photo_{college_id}_{secure_filename(photo_file.filename)}"
                fpath = os.path.join(upload_folder_photos, fname)
                photo_file.save(fpath)
                photo_url = url_for('static', filename=f'uploads/photos/{fname}')

        if 'id_card_proof' in request.files and request.files['id_card_proof'].filename != '':
            card_file = request.files['id_card_proof']
            if card_file and allowed_file(card_file.filename):
                cname = f"card_{college_id}_{secure_filename(card_file.filename)}"
                cpath = os.path.join(upload_folder_cards, cname)
                card_file.save(cpath)
                id_card_proof_url = url_for('static', filename=f'uploads/id_cards/{cname}')

        # Create new user directly in PENDING state (forwarded directly to Admin for approval, no OTP required)
        new_user = User(
            username=college_id,
            email=email,
            role_id=target_role.id,
            is_active=False,
            email_verified=True,
            approval_status='PENDING'
        )
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.flush()

        if role_type == 'STUDENT':
            student = Student(
                user_id=new_user.id,
                college_id_number=college_id,
                first_name=first_name,
                last_name=last_name,
                department_id=dept_id,
                degree_program=degree_program,
                batch_year=batch_year,
                hostel_id=hostel_id,
                room_number=room_number,
                phone=phone,
                photo_url=photo_url,
                id_card_proof_url=id_card_proof_url,
                is_inside_campus=True
            )
            db.session.add(student)
        elif role_type == 'FACULTY':
            faculty = Faculty(
                user_id=new_user.id,
                employee_id=college_id,
                first_name=first_name,
                last_name=last_name,
                department_id=dept_id,
                designation=designation,
                office_location=office_location,
                phone=phone,
                photo_url=photo_url,
                id_card_proof_url=id_card_proof_url,
                is_inside_campus=True
            )
            db.session.add(faculty)

        db.session.commit()

        log_audit('USER_REGISTRATION', f"New {role_type} registration submitted for {college_id} ({full_name}); forwarded directly to Admin for approval.", user_id=new_user.id)
        flash('Registration request submitted successfully! Your account has been forwarded directly to the Admin for approval. You will be able to log in once reviewed.', 'success')
        return redirect(url_for('auth.login'))

    departments = Department.query.all()
    hostels = Hostel.query.all()
    return render_template('auth/register.html', departments=departments, hostels=hostels, current_year=datetime.utcnow().year)


@auth_bp.route('/verify-registration-otp', methods=['GET', 'POST'])
def verify_registration_otp():
    if current_user.is_authenticated:
        return redirect(url_for('auth.index'))

    pending_user_id = session.get('pending_reg_user_id')
    if not pending_user_id:
        flash('No pending email verification found. Please register or log in.', 'warning')
        return redirect(url_for('auth.register'))

    user = db.session.get(User, pending_user_id)
    if not user:
        session.pop('pending_reg_user_id', None)
        flash('Registration session expired. Please register again.', 'warning')
        return redirect(url_for('auth.register'))

    if user.approval_status != 'EMAIL_UNVERIFIED':
        session.pop('pending_reg_user_id', None)
        flash('Your email is already verified. Your registration is with the Admin.', 'info')
        return redirect(url_for('auth.login'))

    if request.method == 'POST':
        submitted_otp = request.form.get('otp_code', '').strip()
        ok, msg = verify_email_otp(user.id, 'REGISTRATION', submitted_otp)
        if not ok:
            flash(msg, 'danger')
            return render_template(
                'auth/verify_otp.html',
                user=user,
                masked_email=mask_email(user.email)
            )

        user.email_verified = True
        user.approval_status = 'PENDING'
        db.session.commit()

        session.pop('pending_reg_user_id', None)

        log_audit('USER_REGISTRATION', f"Email OTP verified for {user.username} ({user.email}); registration forwarded to Admin for approval.", user_id=user.id)
        flash('Email verified successfully! Your registration has been forwarded to the Admin and is now PENDING APPROVAL.', 'success')
        return redirect(url_for('auth.login'))

    return render_template(
        'auth/verify_otp.html',
        user=user,
        masked_email=mask_email(user.email)
    )


@auth_bp.route('/resend-registration-otp', methods=['POST'])
def resend_registration_otp():
    if current_user.is_authenticated:
        return redirect(url_for('auth.index'))

    pending_user_id = session.get('pending_reg_user_id')
    user = db.session.get(User, pending_user_id) if pending_user_id else None
    if not user or user.approval_status != 'EMAIL_UNVERIFIED':
        flash('No unverified registration found.', 'warning')
        return redirect(url_for('auth.register'))

    ok, msg, _sent_real = generate_and_send_otp(user, 'REGISTRATION', respect_cooldown=True)
    if ok:
        log_audit('USER_REGISTRATION_OTP_RESENT', f"Resent email verification OTP to {user.email} for {user.username}", user_id=user.id)
        flash(msg, 'info')
    else:
        flash(msg, 'danger')
    return redirect(url_for('auth.verify_registration_otp'))


@auth_bp.route('/cancel-unverified-registration', methods=['POST'])
def cancel_unverified_registration():
    pending_user_id = session.get('pending_reg_user_id')
    user = db.session.get(User, pending_user_id) if pending_user_id else None
    if user and user.approval_status == 'EMAIL_UNVERIFIED':
        EmailOTP.query.filter_by(user_id=user.id).delete()
        db.session.delete(user)
        db.session.commit()
    session.pop('pending_reg_user_id', None)
    flash('Unverified registration cancelled. You may re-register with the correct details.', 'info')
    return redirect(url_for('auth.register'))


@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for('auth.index'))

    if request.method == 'POST':
        identifier = request.form.get('identifier', '').strip()
        if not identifier:
            flash('Please enter your registered College/Employee ID or Email address.', 'danger')
            return render_template('auth/forgot_password.html')

        user = User.query.filter(
            (User.username.ilike(identifier)) | (User.email.ilike(identifier))
        ).first()

        if not user:
            flash('No registered CampusShield account found matching that ID or email address.', 'danger')
            return render_template('auth/forgot_password.html', identifier=identifier)

        if user.approval_status == 'EMAIL_UNVERIFIED':
            session['pending_reg_user_id'] = user.id
            flash('Your registration email is not verified yet. Please complete email OTP verification first.', 'warning')
            return redirect(url_for('auth.verify_registration_otp'))

        if user.approval_status == 'PENDING':
            flash('Your account is still PENDING Admin approval. Password reset is available once your account is approved.', 'warning')
            return render_template('auth/forgot_password.html', identifier=identifier)

        if user.approval_status == 'REJECTED' or not user.is_active:
            flash('This account is inactive or rejected. Please contact the CampusShield Administrator.', 'danger')
            return render_template('auth/forgot_password.html', identifier=identifier)

        ok, msg, _sent_real = generate_and_send_otp(user, 'PASSWORD_RESET', respect_cooldown=False)
        if not ok:
            flash(msg, 'danger')
            return render_template('auth/forgot_password.html', identifier=identifier)

        session['reset_pw_user_id'] = user.id
        log_audit('PASSWORD_RESET_OTP_SENT', f"Password reset OTP sent to {user.email} for user {user.username}", user_id=user.id)
        flash(f'{msg} Enter the OTP and your new password below.', 'info')
        return redirect(url_for('auth.reset_password'))

    return render_template('auth/forgot_password.html')


@auth_bp.route('/reset-password', methods=['GET', 'POST'])
def reset_password():
    if current_user.is_authenticated:
        return redirect(url_for('auth.index'))

    reset_user_id = session.get('reset_pw_user_id')
    if not reset_user_id:
        flash('Please enter your College ID or Email first to request a password reset OTP.', 'warning')
        return redirect(url_for('auth.forgot_password'))

    user = db.session.get(User, reset_user_id)
    if not user or not user.is_active or user.approval_status != 'APPROVED':
        session.pop('reset_pw_user_id', None)
        flash('Password reset session is no longer valid.', 'danger')
        return redirect(url_for('auth.forgot_password'))

    if request.method == 'POST':
        otp_code = request.form.get('otp_code', '').strip()
        new_password = request.form.get('new_password', '').strip()
        confirm_password = request.form.get('confirm_password', '').strip()

        if len(new_password) < 6:
            flash('New password must be at least 6 characters long.', 'danger')
            return render_template(
                'auth/reset_password.html',
                user=user,
                masked_email=mask_email(user.email)
            )

        if new_password != confirm_password:
            flash('New password and Confirm password do not match.', 'danger')
            return render_template(
                'auth/reset_password.html',
                user=user,
                masked_email=mask_email(user.email)
            )

        ok, msg = verify_email_otp(user.id, 'PASSWORD_RESET', otp_code)
        if not ok:
            flash(msg, 'danger')
            return render_template(
                'auth/reset_password.html',
                user=user,
                masked_email=mask_email(user.email)
            )

        user.set_password(new_password)
        db.session.commit()

        session.pop('reset_pw_user_id', None)

        log_audit('PASSWORD_RESET_SUCCESS', f"User {user.username} reset password via Email OTP.", user_id=user.id)
        create_notification(
            recipient_user_id=user.id,
            title="Password Reset Successful",
            message="Your CampusShield account password was successfully changed using Email OTP verification.",
            notif_type="SECURITY"
        )
        flash('Password updated successfully! You can now sign in with your new password.', 'success')
        return redirect(url_for('auth.login'))

    return render_template(
        'auth/reset_password.html',
        user=user,
        masked_email=mask_email(user.email)
    )


@auth_bp.route('/resend-reset-otp', methods=['POST'])
def resend_reset_otp():
    if current_user.is_authenticated:
        return redirect(url_for('auth.index'))

    reset_user_id = session.get('reset_pw_user_id')
    user = db.session.get(User, reset_user_id) if reset_user_id else None
    if not user or not user.is_active or user.approval_status != 'APPROVED':
        flash('Password reset session expired. Please request again.', 'warning')
        return redirect(url_for('auth.forgot_password'))

    ok, msg, _sent_real = generate_and_send_otp(user, 'PASSWORD_RESET', respect_cooldown=True)
    if ok:
        log_audit('PASSWORD_RESET_OTP_RESENT', f"Resent password reset OTP to {user.email} for {user.username}", user_id=user.id)
        flash(msg, 'info')
    else:
        flash(msg, 'danger')
    return redirect(url_for('auth.reset_password'))

@auth_bp.route('/logout')
@login_required
def logout():
    log_audit('LOGOUT', f"User {current_user.username} logged out.", user_id=current_user.id)
    logout_user()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('auth.login'))

@auth_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    student = Student.query.filter_by(user_id=current_user.id).first()
    faculty = Faculty.query.filter_by(user_id=current_user.id).first()
    guard = SecurityGuard.query.filter_by(user_id=current_user.id).first()

    if request.method == 'POST':
        is_admin = (current_user.role_name == 'ADMIN')
        has_photo_file = bool('photo_file' in request.files and request.files['photo_file'].filename)
        has_photo_url = bool(request.form.get('photo_url', '').strip())

        # Strict Security Policy: Registered non-admin users cannot update their identification photo or phone number
        if not is_admin and (has_photo_file or has_photo_url):
            flash("Policy Notice: Registered users cannot update their identification photograph. Only a Campus Administrator can change your official photo.", "danger")
            return redirect(url_for('auth.profile'))

        phone_input = request.form.get('phone', '').strip()
        if not is_admin and phone_input:
            flash("Policy Notice: Registered users cannot update their phone number. Only a Campus Administrator can update official profile data.", "danger")
            return redirect(url_for('auth.profile'))

        new_photo_url = None
        
        # 1. Handle File Upload (Admin only)
        if is_admin:
            file = request.files.get('photo_file')
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else 'jpg'
                new_filename = f"profile_{current_user.id}_{int(datetime.utcnow().timestamp())}.{ext}"
                upload_dir = os.path.join(current_app.root_path, 'static', 'uploads', 'photos')
                os.makedirs(upload_dir, exist_ok=True)
                file.save(os.path.join(upload_dir, new_filename))
                new_photo_url = url_for('static', filename=f'uploads/photos/{new_filename}')
            
            # 2. Handle Image URL input (Admin only)
            url_input = request.form.get('photo_url', '').strip()
            if url_input and not new_photo_url:
                new_photo_url = url_input

        phone_input = request.form.get('phone', '').strip()
        if phone_input != '':
            phone_err = validate_user_phone(phone_input, exclude_user_id=current_user.id)
            if phone_err:
                flash(phone_err, 'danger')
                return redirect(url_for('auth.profile'))

        if new_photo_url or phone_input:
            if guard:
                if new_photo_url:
                    guard.photo_url = new_photo_url
                if phone_input:
                    guard.phone = phone_input
            elif student:
                if new_photo_url:
                    student.photo_url = new_photo_url
                if phone_input:
                    student.phone = phone_input
            elif faculty:
                if new_photo_url:
                    faculty.photo_url = new_photo_url
                if phone_input:
                    faculty.phone = phone_input
            
            db.session.commit()
            msg = "Profile details updated successfully!" if new_photo_url else "Contact phone number updated successfully!"
            flash(msg, 'success')
            log_audit('PROFILE_UPDATE', f"User {current_user.username} updated profile details.", user_id=current_user.id)
            return redirect(url_for('auth.profile'))
        else:
            flash('No changes provided to update.', 'warning')

    return render_template('auth/profile.html', student=student, faculty=faculty, guard=guard)

