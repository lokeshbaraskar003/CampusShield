import os
from datetime import datetime
from functools import wraps
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash
from app import db
from app.models import (
    User, Role, Student, Faculty, SecurityGuard,
    Department, Hostel, Gate, Visitor, PreRegistration, AccessLog, BlacklistedVisitor, AuditLog, SystemSetting,
    EmailOTP, Notification
)
from app.services import log_audit, run_archival, create_notification, send_approval_email, validate_user_phone

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role_name != 'ADMIN':
            flash('Access Denied: Administrative privileges required.', 'danger')
            return redirect(url_for('auth.index'))
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    total_students = Student.query.join(User).filter(User.approval_status != 'EMAIL_UNVERIFIED').count()
    total_faculty = Faculty.query.join(User).filter(User.approval_status != 'EMAIL_UNVERIFIED').count()
    total_guards = SecurityGuard.query.count()
    total_visitors = Visitor.query.count()
    active_inside = AccessLog.query.filter_by(status='INSIDE').count()
    pending_approvals = User.query.filter_by(approval_status='PENDING').count()
    blacklisted_count = BlacklistedVisitor.query.filter_by(status='ACTIVE').count()
    
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    today_logs = AccessLog.query.filter(AccessLog.entry_time >= today_start).count()
    recent_logs = AccessLog.query.order_by(AccessLog.entry_time.desc()).limit(8).all()
    recent_events = AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(8).all()
    pending_users = User.query.filter_by(approval_status='PENDING').limit(5).all()
    active_occupants = AccessLog.query.filter_by(status='INSIDE').order_by(AccessLog.entry_time.desc()).limit(6).all()
    
    return render_template('admin/dashboard.html',
                           total_students=total_students,
                           total_faculty=total_faculty,
                           total_guards=total_guards,
                           total_visitors=total_visitors,
                           active_inside=active_inside,
                           pending_approvals=pending_approvals,
                           blacklisted_count=blacklisted_count,
                           today_logs=today_logs,
                           recent_logs=recent_logs,
                           recent_events=recent_events,
                           pending_users=pending_users,
                           active_occupants=active_occupants)

def perform_delete_user(user, admin_user):
    """
    Safely and permanently deletes a user account while preserving historical campus gate logs.
    """
    if user.id == admin_user.id:
        return False, "Security Violation: You cannot delete your own logged-in administrator account."

    if user.role and user.role.name == 'ADMIN':
        admin_count = User.query.join(Role).filter(Role.name == 'ADMIN', User.is_active == True).count()
        if admin_count <= 1:
            return False, "Operation Blocked: Cannot delete the only remaining active Administrator account."

    target_username = user.username
    target_role_name = user.role_name
    target_email = user.email

    # 1. Preserve campus gate history by unlinking foreign keys in AccessLog
    if user.student_profile:
        AccessLog.query.filter_by(student_id=user.student_profile.id).update({'student_id': None})
    if user.faculty_profile:
        AccessLog.query.filter_by(faculty_id=user.faculty_profile.id).update({'faculty_id': None})
    if user.guard_profile:
        AccessLog.query.filter_by(guard_id=user.guard_profile.id).update({'guard_id': None})
        AccessLog.query.filter_by(exit_guard_id=user.guard_profile.id).update({'exit_guard_id': None})

    AccessLog.query.filter_by(host_user_id=user.id).update({'host_user_id': None})

    # 2. Clean up Pre-Registrations created by this user
    user_pre_regs = PreRegistration.query.filter_by(created_by_user_id=user.id).all()
    for pr in user_pre_regs:
        AccessLog.query.filter_by(pre_registration_id=pr.id).update({'pre_registration_id': None})
        db.session.delete(pr)

    # 3. Disassociate AuditLog entries
    AuditLog.query.filter_by(user_id=user.id).update({'user_id': None})

    # 4. Remove Email OTPs and Notifications
    EmailOTP.query.filter_by(user_id=user.id).delete()
    Notification.query.filter_by(recipient_user_id=user.id).delete()

    # 5. Reassign any blacklist entries created by this user to current admin
    BlacklistedVisitor.query.filter_by(added_by_user_id=user.id).update({'added_by_user_id': admin_user.id})

    # 6. Delete user account (cascades to Student/Faculty/SecurityGuard profile)
    db.session.delete(user)
    db.session.commit()

    log_audit("USER_DELETE", f"Admin {admin_user.username} permanently deleted user account '{target_username}' ({target_email}, Role: {target_role_name})")
    return True, f"User account '{target_username}' ({target_role_name}) has been permanently deleted from the system."

def perform_update_user(user, admin_user, form_data, files=None):
    """
    Updates user credentials, profile information, role, or approval state.
    """
    username = (form_data.get('username') or '').strip().upper()
    email = (form_data.get('email') or '').strip().lower()
    phone = (form_data.get('phone') or '').strip()
    first_name = (form_data.get('first_name') or '').strip()
    last_name = (form_data.get('last_name') or '').strip()

    if username and username != user.username:
        existing_u = User.query.filter(User.username == username, User.id != user.id).first()
        if existing_u:
            return False, f"College ID / Username '{username}' is already in use by another account."
        user.username = username
        if user.student_profile:
            user.student_profile.college_id_number = username
        if user.faculty_profile:
            user.faculty_profile.employee_id = username
        if user.guard_profile:
            user.guard_profile.badge_number = username

    if email and email != user.email:
        existing_e = User.query.filter(User.email == email, User.id != user.id).first()
        if existing_e:
            return False, f"Email '{email}' is already in use by user '{existing_e.username}'."
        user.email = email

    if phone:
        phone_err = validate_user_phone(phone, exclude_user_id=user.id)
        if phone_err:
            return False, phone_err

    # Update child profile attributes
    if user.student_profile:
        if first_name:
            user.student_profile.first_name = first_name
        user.student_profile.last_name = last_name
        if phone:
            user.student_profile.phone = phone

        dept_id_raw = form_data.get('department_id')
        if dept_id_raw is not None:
            try:
                dept_id = int(dept_id_raw)
                if db.session.get(Department, dept_id):
                    user.student_profile.department_id = dept_id
            except (ValueError, TypeError):
                pass

        degree_prog = (form_data.get('degree_program') or '').strip()
        if degree_prog:
            user.student_profile.degree_program = degree_prog

        batch_yr_raw = form_data.get('batch_year')
        if batch_yr_raw:
            try:
                batch_yr = int(batch_yr_raw)
                if 2000 <= batch_yr <= 2035:
                    user.student_profile.batch_year = batch_yr
            except (ValueError, TypeError):
                pass

        hostel_id_raw = form_data.get('hostel_id')
        if hostel_id_raw is not None:
            hostel_id_str = str(hostel_id_raw).strip()
            if hostel_id_str.isdigit() and db.session.get(Hostel, int(hostel_id_str)):
                user.student_profile.hostel_id = int(hostel_id_str)
            elif hostel_id_str in ('', '0', 'None'):
                user.student_profile.hostel_id = None

        room_no = form_data.get('room_number')
        if room_no is not None:
            user.student_profile.room_number = room_no.strip() or None

    elif user.faculty_profile:
        if first_name:
            user.faculty_profile.first_name = first_name
        user.faculty_profile.last_name = last_name
        if phone:
            user.faculty_profile.phone = phone

        dept_id_raw = form_data.get('department_id')
        if dept_id_raw is not None:
            try:
                dept_id = int(dept_id_raw)
                if db.session.get(Department, dept_id):
                    user.faculty_profile.department_id = dept_id
            except (ValueError, TypeError):
                pass

        desig = (form_data.get('designation') or '').strip()
        if desig:
            user.faculty_profile.designation = desig

        office_loc = form_data.get('office_location')
        if office_loc is not None:
            user.faculty_profile.office_location = office_loc.strip() or None

    elif user.guard_profile:
        if first_name:
            user.guard_profile.first_name = first_name
        user.guard_profile.last_name = last_name
        if phone:
            user.guard_profile.phone = phone

        raw_gate = form_data.get('assigned_gate_id')
        if raw_gate is not None:
            raw_gate_str = str(raw_gate).strip()
            if raw_gate_str.isdigit() and db.session.get(Gate, int(raw_gate_str)):
                user.guard_profile.assigned_gate_id = int(raw_gate_str)
            elif raw_gate_str in ('', '0', 'None'):
                user.guard_profile.assigned_gate_id = None

    # Status / Approval updates
    new_approval = (form_data.get('approval_status') or '').strip().upper()
    if new_approval in ('APPROVED', 'PENDING', 'REJECTED'):
        user.approval_status = new_approval
        if new_approval == 'APPROVED':
            user.is_active = True
            user.rejection_reason = None
        elif new_approval == 'REJECTED':
            user.is_active = False
            reason = (form_data.get('rejection_reason') or '').strip()
            if reason:
                user.rejection_reason = reason

    is_active_val = form_data.get('is_active')
    if is_active_val is not None:
        if user.id == admin_user.id and is_active_val in ('0', 'false', 'False'):
            pass  # protect self deactivation
        else:
            user.is_active = is_active_val in ('1', 'true', 'True', True)

    # Role update (cannot change own admin role)
    role_id_raw = form_data.get('role_id')
    if role_id_raw and user.id != admin_user.id:
        try:
            r_id = int(role_id_raw)
            if db.session.get(Role, r_id):
                user.role_id = r_id
        except (ValueError, TypeError):
            pass

    # Optional Password Reset
    new_password = (form_data.get('new_password') or '').strip()
    if new_password:
        user.set_password(new_password)

    # Admin Official Identification Photograph Update
    new_photo_url = None
    if files and 'new_photo_file' in files:
        p_file = files['new_photo_file']
        if p_file and p_file.filename and '.' in p_file.filename and p_file.filename.rsplit('.', 1)[1].lower() in {'png', 'jpg', 'jpeg', 'webp'}:
            p_name = secure_filename(p_file.filename)
            ext = p_name.rsplit('.', 1)[1].lower() if '.' in p_name else 'jpg'
            new_pname = f"photo_{user.username}_{int(datetime.utcnow().timestamp())}.{ext}"
            upload_dir = os.path.join(current_app.root_path, 'static', 'uploads', 'photos')
            os.makedirs(upload_dir, exist_ok=True)
            p_file.save(os.path.join(upload_dir, new_pname))
            new_photo_url = url_for('static', filename=f'uploads/photos/{new_pname}')

    if not new_photo_url:
        raw_purl = (form_data.get('new_photo_url') or '').strip()
        if raw_purl:
            new_photo_url = raw_purl

    if new_photo_url:
        if user.student_profile:
            user.student_profile.photo_url = new_photo_url
        elif user.faculty_profile:
            user.faculty_profile.photo_url = new_photo_url
        elif user.guard_profile:
            user.guard_profile.photo_url = new_photo_url
        log_audit("PHOTO_UPDATE", f"Admin {admin_user.username} updated official photograph for user '{user.username}'")

    # Admin Official ID Card Proof Update
    new_id_card_url = None
    if files and 'new_id_card_file' in files:
        c_file = files['new_id_card_file']
        if c_file and c_file.filename and '.' in c_file.filename and c_file.filename.rsplit('.', 1)[1].lower() in {'png', 'jpg', 'jpeg', 'webp', 'pdf'}:
            c_name = secure_filename(c_file.filename)
            ext = c_name.rsplit('.', 1)[1].lower() if '.' in c_name else 'jpg'
            new_cname = f"card_{user.username}_{int(datetime.utcnow().timestamp())}.{ext}"
            upload_dir_cards = os.path.join(current_app.root_path, 'static', 'uploads', 'id_cards')
            os.makedirs(upload_dir_cards, exist_ok=True)
            c_file.save(os.path.join(upload_dir_cards, new_cname))
            new_id_card_url = url_for('static', filename=f'uploads/id_cards/{new_cname}')

    if new_id_card_url:
        if user.student_profile:
            user.student_profile.id_card_proof_url = new_id_card_url
        elif user.faculty_profile:
            user.faculty_profile.id_card_proof_url = new_id_card_url
        elif user.guard_profile:
            user.guard_profile.id_card_proof_url = new_id_card_url
        log_audit("ID_PROOF_UPDATE", f"Admin {admin_user.username} updated ID card proof for user '{user.username}'")

    db.session.commit()
    log_audit("USER_UPDATE", f"Admin {admin_user.username} updated profile for user '{user.username}' ({user.email}, Role: {user.role_name})")
    return True, f"User account details for '{user.username}' updated successfully."

@admin_bp.route('/users', methods=['GET', 'POST'])
@login_required
@admin_required
def users():
    if request.method == 'POST':
        action = request.form.get('action') # create_user, approve, reject, toggle_active, change_role
        
        if action == 'create_user':
            username = request.form.get('username', '').strip()
            email = request.form.get('email', '').strip().lower()
            password = request.form.get('password', '').strip()
            role_name = 'GUARD'  # Admin only creates Security Guard profiles; students/faculty register via public portal
            full_name = request.form.get('full_name', '').strip()
            phone = request.form.get('phone', '').strip()
            raw_gate_id = request.form.get('assigned_gate_id', '').strip()
            assigned_gate_id = int(raw_gate_id) if raw_gate_id.isdigit() else None
            phone_err = validate_user_phone(phone) if phone else None
            
            if not username or not email or not password:
                flash("Badge ID / Username, email, and password are required.", "danger")
            elif phone_err:
                flash(phone_err, "danger")
            elif User.query.filter((User.username == username) | (User.email == email)).first():
                flash(f"User with username/badge '{username}' or email '{email}' already exists.", "warning")
            else:
                # Handle Guard Photo Upload
                guard_photo_url = 'https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=400'
                if request.files and 'photo_file' in request.files:
                    p_file = request.files['photo_file']
                    if p_file and p_file.filename and '.' in p_file.filename and p_file.filename.rsplit('.', 1)[1].lower() in {'png', 'jpg', 'jpeg', 'webp'}:
                        p_name = secure_filename(p_file.filename)
                        ext = p_name.rsplit('.', 1)[1].lower() if '.' in p_name else 'jpg'
                        fname = f"photo_{username}_{int(datetime.utcnow().timestamp())}.{ext}"
                        upload_dir = os.path.join(current_app.root_path, 'static', 'uploads', 'photos')
                        os.makedirs(upload_dir, exist_ok=True)
                        p_file.save(os.path.join(upload_dir, fname))
                        guard_photo_url = url_for('static', filename=f'uploads/photos/{fname}')

                # Handle Guard ID Card Proof Upload
                guard_id_card_url = None
                if request.files and 'id_card_file' in request.files:
                    c_file = request.files['id_card_file']
                    if c_file and c_file.filename and '.' in c_file.filename and c_file.filename.rsplit('.', 1)[1].lower() in {'png', 'jpg', 'jpeg', 'webp', 'pdf'}:
                        c_name = secure_filename(c_file.filename)
                        ext = c_name.rsplit('.', 1)[1].lower() if '.' in c_name else 'jpg'
                        c_fname = f"card_{username}_{int(datetime.utcnow().timestamp())}.{ext}"
                        upload_dir_cards = os.path.join(current_app.root_path, 'static', 'uploads', 'id_cards')
                        os.makedirs(upload_dir_cards, exist_ok=True)
                        c_file.save(os.path.join(upload_dir_cards, c_fname))
                        guard_id_card_url = url_for('static', filename=f'uploads/id_cards/{c_fname}')

                role = Role.query.filter_by(name='GUARD').first()
                new_user = User(
                    username=username,
                    email=email,
                    password_hash=generate_password_hash(password),
                    role_id=role.id,
                    is_active=True,
                    approval_status='APPROVED'
                )
                db.session.add(new_user)
                db.session.flush()
                
                guard_name = full_name or username
                name_parts = guard_name.split(None, 1)
                g_first = name_parts[0]
                g_last = name_parts[1] if len(name_parts) > 1 else 'Guard'
                guard_profile = SecurityGuard(
                    user_id=new_user.id,
                    first_name=g_first,
                    last_name=g_last,
                    badge_number=username.upper(),
                    assigned_gate_id=assigned_gate_id,
                    phone=phone or f"900000{new_user.id:04d}",
                    photo_url=guard_photo_url,
                    id_card_proof_url=guard_id_card_url
                )
                db.session.add(guard_profile)
                
                db.session.commit()
                flash(f"New Security Guard account '{username}' created and activated successfully!", "success")
                log_audit("GUARD_CREATE", f"Created new Security Guard account '{username}' (Badge: {username.upper()})")
        else:
            user_id = request.form.get('user_id', type=int)
            user = db.session.get(User, user_id) if user_id else None
            if not user:
                flash("Selected user record could not be found.", "danger")
                return redirect(url_for('admin.users'))
            
            if action == 'approve':
                user.is_active = True
                user.approval_status = 'APPROVED'
                user.rejection_reason = None
                db.session.commit()
                flash(f"User registration for {user.username} has been APPROVED. Approval email dispatched to {user.email}.", "success")
                log_audit("USER_APPROVAL", f"Approved user {user.username} ({user.email})")
                send_approval_email(user)
            elif action == 'reject':
                if user.id == current_user.id:
                    flash("You cannot reject your own administrator account.", "danger")
                    return redirect(url_for('admin.users'))
                reason = request.form.get('rejection_reason', 'Submitted details do not match college records').strip()
                user.is_active = False
                user.approval_status = 'REJECTED'
                user.rejection_reason = reason
                db.session.commit()
                flash(f"User registration for {user.username} has been REJECTED. Reason: {reason}.", "warning")
                log_audit("USER_REJECTION", f"Rejected user {user.username} (Reason: {reason})")
            elif action == 'toggle_active':
                if user.id == current_user.id:
                    flash("You cannot deactivate your own active administrator account.", "danger")
                    return redirect(url_for('admin.users'))
                user.is_active = not user.is_active
                db.session.commit()
                status_str = "activated" if user.is_active else "deactivated"
                flash(f"User {user.username} successfully {status_str}.", "info")
                log_audit("USER_TOGGLE", f"User {user.username} set to {status_str}")
            elif action == 'change_role':
                new_role_id = request.form.get('role_id', type=int)
                if new_role_id and db.session.get(Role, new_role_id):
                    user.role_id = new_role_id
                    db.session.commit()
                    flash(f"Role updated for user {user.username}.", "success")
                    log_audit("ROLE_CHANGE", f"Updated role for user {user.username}")
            elif action == 'delete_user':
                ok, msg = perform_delete_user(user, current_user)
                flash(msg, "success" if ok else "danger")
                return redirect(url_for('admin.users'))
            elif action in ('update_user', 'edit_user'):
                ok, msg = perform_update_user(user, current_user, request.form, request.files)
                flash(msg, "success" if ok else "danger")
                return redirect(url_for('admin.users'))
            
    filter_status = request.args.get('status', '').strip()
    search_query = request.args.get('q', '').strip()
    review_id = request.args.get('review', type=int)

    query = User.query.filter(User.approval_status != 'EMAIL_UNVERIFIED')
    if filter_status:
        query = query.filter_by(approval_status=filter_status)

    if search_query:
        clean_q = search_query.strip()
        search_pattern = f"%{clean_q}%"
        query = query.outerjoin(Student, User.id == Student.user_id)\
                     .outerjoin(Faculty, User.id == Faculty.user_id)\
                     .outerjoin(SecurityGuard, User.id == SecurityGuard.user_id)\
                     .filter(
                         (User.username.ilike(search_pattern)) |
                         (Student.college_id_number.ilike(search_pattern)) |
                         (Faculty.employee_id.ilike(search_pattern)) |
                         (SecurityGuard.badge_number.ilike(search_pattern)) |
                         (User.email.ilike(search_pattern)) |
                         (Student.first_name.ilike(search_pattern)) |
                         (Student.last_name.ilike(search_pattern)) |
                         (Faculty.first_name.ilike(search_pattern)) |
                         (Faculty.last_name.ilike(search_pattern))
                     ).distinct()
        
    users_list = query.order_by(User.created_at.desc()).all()
    roles = Role.query.all()
    gates = Gate.query.filter_by(is_active=True).all()
    departments = Department.query.order_by(Department.name).all()
    hostels = Hostel.query.order_by(Hostel.name).all()
    pending_count = User.query.filter_by(approval_status='PENDING').count()
    return render_template(
        'admin/users.html',
        users=users_list,
        roles=roles,
        gates=gates,
        departments=departments,
        hostels=hostels,
        pending_count=pending_count,
        filter_status=filter_status,
        search_query=search_query,
        review_id=review_id
    )

@admin_bp.route('/delete-user/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def delete_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        flash("User record could not be found.", "danger")
        return redirect(url_for('admin.users'))
    ok, msg = perform_delete_user(user, current_user)
    flash(msg, "success" if ok else "danger")
    return redirect(url_for('admin.users'))

@admin_bp.route('/update-user/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def update_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        flash("User record could not be found.", "danger")
        return redirect(url_for('admin.users'))
    ok, msg = perform_update_user(user, current_user, request.form, request.files)
    flash(msg, "success" if ok else "danger")
    return redirect(url_for('admin.users'))

@admin_bp.route('/departments', methods=['GET', 'POST'])
@login_required
@admin_required
def departments():
    if request.method == 'POST':
        action = request.form.get('action', 'add')
        
        if action == 'edit':
            dept_id = request.form.get('dept_id', type=int)
            dept = db.session.get(Department, dept_id) if dept_id else None
            if not dept:
                flash('Department not found.', 'danger')
            else:
                code = request.form.get('code', '').strip().upper()
                name = request.form.get('name', '').strip()
                location = request.form.get('location', '').strip()
                if not code or not name:
                    flash('Department code and name are required.', 'danger')
                else:
                    existing = Department.query.filter(Department.code == code, Department.id != dept.id).first()
                    if existing:
                        flash(f'Department code "{code}" is already in use by another department.', 'warning')
                    else:
                        old_code = dept.code
                        dept.code = code
                        dept.name = name
                        dept.building_location = location
                        db.session.commit()
                        flash(f'Department {name} ({code}) updated successfully.', 'success')
                        log_audit("DEPT_EDIT", f"Updated department {old_code} -> {code}")
                        
        elif action == 'delete':
            dept_id = request.form.get('dept_id', type=int)
            dept = db.session.get(Department, dept_id) if dept_id else None
            if not dept:
                flash('Department not found.', 'danger')
            else:
                stu_count = Student.query.filter_by(department_id=dept.id).count()
                fac_count = Faculty.query.filter_by(department_id=dept.id).count()
                total_in_use = stu_count + fac_count
                if total_in_use > 0:
                    flash(f'Cannot delete department "{dept.name}" ({dept.code}) because {total_in_use} registered student(s)/faculty member(s) are currently associated with it.', 'danger')
                else:
                    code = dept.code
                    name = dept.name
                    db.session.delete(dept)
                    db.session.commit()
                    flash(f'Department {name} ({code}) deleted successfully.', 'success')
                    log_audit("DEPT_DELETE", f"Deleted department {code} ({name})")
                    
        else: # 'add'
            code = request.form.get('code', '').strip().upper()
            name = request.form.get('name', '').strip()
            location = request.form.get('location', '').strip()
            
            if not code or not name:
                flash('Department code and name are required.', 'danger')
            elif Department.query.filter_by(code=code).first():
                flash(f'Department code "{code}" already exists.', 'warning')
            else:
                dept = Department(code=code, name=name, building_location=location)
                db.session.add(dept)
                db.session.commit()
                flash(f'Department {name} ({code}) added.', 'success')
                log_audit("DEPT_ADD", f"Added department {code}")
                
    depts = Department.query.order_by(Department.code.asc()).all()
    return render_template('admin/departments.html', departments=depts)

@admin_bp.route('/hostels', methods=['GET', 'POST'])
@login_required
@admin_required
def hostels():
    if request.method == 'POST':
        action = request.form.get('action', 'add')
        
        if action == 'edit':
            hostel_id = request.form.get('hostel_id', type=int)
            hostel = db.session.get(Hostel, hostel_id) if hostel_id else None
            if not hostel:
                flash('Hostel not found.', 'danger')
            else:
                name = request.form.get('name', '').strip()
                capacity_raw = request.form.get('capacity', '').strip()
                capacity = int(capacity_raw) if capacity_raw.isdigit() else None
                warden = request.form.get('warden_contact', '').strip()
                if not name:
                    flash('Hostel name is required.', 'danger')
                elif capacity_raw and (capacity is None or capacity <= 0):
                    flash('Hostel capacity must be a positive number.', 'danger')
                else:
                    existing = Hostel.query.filter(db.func.lower(Hostel.name) == name.lower(), Hostel.id != hostel.id).first()
                    if existing:
                        flash(f'Hostel "{name}" already exists.', 'warning')
                    else:
                        old_name = hostel.name
                        hostel.name = name
                        hostel.capacity = capacity
                        hostel.warden_contact = warden
                        db.session.commit()
                        flash(f'Hostel "{name}" updated successfully.', 'success')
                        log_audit("HOSTEL_EDIT", f"Updated hostel {old_name} -> {name}")
                        
        elif action == 'delete':
            hostel_id = request.form.get('hostel_id', type=int)
            hostel = db.session.get(Hostel, hostel_id) if hostel_id else None
            if not hostel:
                flash('Hostel not found.', 'danger')
            else:
                stu_count = Student.query.filter_by(hostel_id=hostel.id).count()
                if stu_count > 0:
                    flash(f'Cannot delete hostel "{hostel.name}" because {stu_count} student(s) currently reside in it.', 'danger')
                else:
                    name = hostel.name
                    db.session.delete(hostel)
                    db.session.commit()
                    flash(f'Hostel "{name}" deleted successfully.', 'success')
                    log_audit("HOSTEL_DELETE", f"Deleted hostel {name}")
                    
        else: # 'add'
            name = request.form.get('name', '').strip()
            capacity = request.form.get('capacity', type=int)
            warden = request.form.get('warden_contact', '').strip()
            
            if not name:
                flash('Hostel name is required.', 'danger')
            elif capacity is not None and capacity <= 0:
                flash('Hostel capacity must be a positive number.', 'danger')
            elif Hostel.query.filter(db.func.lower(Hostel.name) == name.lower()).first():
                flash(f'Hostel "{name}" already exists.', 'warning')
            else:
                hostel = Hostel(name=name, capacity=capacity, warden_contact=warden)
                db.session.add(hostel)
                db.session.commit()
                flash(f'Hostel {name} added.', 'success')
                log_audit("HOSTEL_ADD", f"Added hostel {name}")
                
    hostels_list = Hostel.query.order_by(Hostel.name.asc()).all()
    return render_template('admin/hostels.html', hostels=hostels_list)

@admin_bp.route('/gates', methods=['GET', 'POST'])
@login_required
@admin_required
def gates():
    if request.method == 'POST':
        action = request.form.get('action', 'add')
        if action == 'toggle':
            gate_id = request.form.get('gate_id', type=int)
            gate = db.session.get(Gate, gate_id) if gate_id else None
            if gate:
                gate.is_active = not gate.is_active
                db.session.commit()
                state = 'activated' if gate.is_active else 'deactivated'
                flash(f'Gate {gate.name} ({gate.gate_number}) {state}.', 'info')
                log_audit("GATE_TOGGLE", f"Gate {gate.gate_number} set to {state}")
                
        elif action == 'edit':
            gate_id = request.form.get('gate_id', type=int)
            gate = db.session.get(Gate, gate_id) if gate_id else None
            if not gate:
                flash('Gate not found.', 'danger')
            else:
                gate_num = request.form.get('gate_number', '').strip()
                name = request.form.get('name', '').strip()
                location = request.form.get('location', '').strip()
                if not gate_num or not name:
                    flash('Gate number and gate name are required.', 'danger')
                else:
                    existing = Gate.query.filter(db.func.lower(Gate.gate_number) == gate_num.lower(), Gate.id != gate.id).first()
                    if existing:
                        flash(f'Gate "{gate_num}" already exists.', 'warning')
                    else:
                        old_num = gate.gate_number
                        gate.gate_number = gate_num
                        gate.name = name
                        gate.location_description = location
                        db.session.commit()
                        flash(f'Gate {gate_num} updated successfully.', 'success')
                        log_audit("GATE_EDIT", f"Updated gate {old_num} -> {gate_num}")
                        
        elif action == 'delete':
            gate_id = request.form.get('gate_id', type=int)
            gate = db.session.get(Gate, gate_id) if gate_id else None
            if not gate:
                flash('Gate not found.', 'danger')
            else:
                if gate.gate_number in ['South Gate', 'North Gate', 'SG-01', 'NG-01']:
                    flash(f'Default gate "{gate.name}" ({gate.gate_number}) is a protected 24x7 system gate and cannot be deleted.', 'warning')
                else:
                    guard_count = SecurityGuard.query.filter_by(assigned_gate_id=gate.id).count()
                    log_count = AccessLog.query.filter((AccessLog.gate_id == gate.id) | (AccessLog.exit_gate_id == gate.id)).count()
                    if guard_count > 0 or log_count > 0:
                        flash(f'Cannot delete gate "{gate.name}" ({gate.gate_number}) because {guard_count} guard(s) and {log_count} access log record(s) reference it. You can deactivate it instead.', 'danger')
                    else:
                        g_num = gate.gate_number
                        db.session.delete(gate)
                        db.session.commit()
                        flash(f'Gate {g_num} deleted successfully.', 'success')
                        log_audit("GATE_DELETE", f"Deleted gate {g_num}")
                        
        else:
            gate_num = request.form.get('gate_number', '').strip()
            name = request.form.get('name', '').strip()
            location = request.form.get('location', '').strip()
            
            if not gate_num or not name:
                flash('Gate number and gate name are required.', 'danger')
            elif Gate.query.filter(db.func.lower(Gate.gate_number) == gate_num.lower()).first():
                flash(f'Gate "{gate_num}" already exists.', 'warning')
            else:
                gate = Gate(gate_number=gate_num, name=name, location_description=location)
                db.session.add(gate)
                db.session.commit()
                flash(f'Gate {gate_num} added.', 'success')
                log_audit("GATE_ADD", f"Added gate {gate_num}")
            
    gates_list = Gate.query.all()
    return render_template('admin/gates.html', gates=gates_list)

@admin_bp.route('/blacklist', methods=['GET', 'POST'])
@login_required
@admin_required
def blacklist():
    if request.method == 'POST':
        action = request.form.get('action', 'add')
        if action == 'add':
            name = request.form.get('name', '').strip()
            phone = request.form.get('phone', '').strip()
            govt_id = request.form.get('govt_id', '').strip().upper()
            reason = request.form.get('reason', '').strip()
            phone_err = validate_user_phone(phone) if phone else None
            
            if not name or not reason:
                flash('Full name and reason for blacklisting are required.', 'danger')
            elif phone_err:
                flash(phone_err, 'danger')
            else:
                entry = BlacklistedVisitor(
                    name=name,
                    phone=phone or None,
                    govt_id_number=govt_id or None,
                    reason=reason,
                    added_by_user_id=current_user.id
                )
                db.session.add(entry)
                db.session.commit()
                flash(f'Individual {name} added to security blacklist.', 'warning')
                log_audit("BLACKLIST_ADD", f"Blacklisted {name} (Reason: {reason})")
        elif action in ('remove', 'reactivate'):
            bl_id = request.form.get('bl_id', type=int)
            bl_entry = db.session.get(BlacklistedVisitor, bl_id) if bl_id else None
            if bl_entry:
                bl_entry.status = 'INACTIVE' if action == 'remove' else 'ACTIVE'
                db.session.commit()
                verb = 'deactivated' if action == 'remove' else 'reactivated'
                flash(f'Blacklist entry for {bl_entry.name} {verb}.', 'info')
                log_audit("BLACKLIST_UPDATE", f"{verb.title()} blacklist for {bl_entry.name}")
            
    blacklist_records = BlacklistedVisitor.query.order_by(BlacklistedVisitor.created_at.desc()).all()
    return render_template('admin/blacklist.html', blacklist=blacklist_records)

@admin_bp.route('/audit-logs')
@login_required
@admin_required
def audit_logs():
    logs = AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(200).all()
    return render_template('admin/audit_logs.html', logs=logs)

@admin_bp.route('/settings', methods=['GET', 'POST'])
@login_required
@admin_required
def settings():
    if request.method == 'POST':
        raw_days = request.form.get('retention_period_days', '30').strip()
        if not raw_days.isdigit() or not (7 <= int(raw_days) <= 365):
            flash('Retention period must be a whole number between 7 and 365 days.', 'danger')
        else:
            retention_days = str(int(raw_days))
            setting = SystemSetting.query.filter_by(key='retention_period_days').first()
            if not setting:
                setting = SystemSetting(key='retention_period_days', value=retention_days, description='Data retention period in days')
                db.session.add(setting)
            else:
                setting.value = retention_days
            db.session.commit()
            flash(f'Retention period updated to {retention_days} days.', 'success')
            log_audit("SETTINGS_CHANGE", f"Retention period set to {retention_days} days")
        
    retention_setting = SystemSetting.query.filter_by(key='retention_period_days').first()
    retention_val = retention_setting.value if retention_setting else '30'
    return render_template('admin/settings.html', retention_val=retention_val)

@admin_bp.route('/run-archival-now', methods=['POST'])
@login_required
@admin_required
def archive_now():
    count = run_archival()
    flash(f"Manual Archival Executed successfully. Migrated {count} completed historical records.", "info")
    return redirect(url_for('admin.settings'))
