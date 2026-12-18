import json
import random
import re
from datetime import datetime
from app import db
from app.models import AccessLog, Student, Faculty, Visitor, PreRegistration, BlacklistedVisitor, Gate, SecurityGuard, User, VisitorCategory
from app.services.audit_service import log_audit
from app.services.notification_service import create_notification

def generate_access_code():
    return f"LOG-{random.randint(100000, 999999)}"

def expire_past_pre_registrations():
    """Automatically cancels PRE_REGISTERED/APPROVED pre-registrations whose visit_date has passed."""
    today = datetime.now().date()
    expired_list = PreRegistration.query.filter(
        PreRegistration.visit_date < today,
        PreRegistration.status.in_(['PRE_REGISTERED', 'APPROVED'])
    ).all()

    if not expired_list:
        return 0

    for pre in expired_list:
        pre.status = 'CANCELLED'
        if pre.created_by_user_id:
            create_notification(
                recipient_user_id=pre.created_by_user_id,
                title="Pre-Registration Cancelled (Date Passed)",
                message=f"Pre-registration pass {pre.reference_code} for {pre.visitor_name} (scheduled for {pre.visit_date}) was automatically cancelled because the visit date has passed.",
                notif_type="PRE_REG"
            )

    db.session.commit()
    log_audit("PRE_REG_AUTO_CANCEL", f"Automatically cancelled {len(expired_list)} past-date pre-registration(s).")
    return len(expired_list)

def parse_valid_visit_date(visit_date_str):
    """Parses YYYY-MM-DD visit_date and rejects any date earlier than today."""
    try:
        visit_date = datetime.strptime((visit_date_str or '').strip(), '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return None, "Please enter a valid expected visit date."

    if visit_date < datetime.now().date():
        return None, "Visit date cannot be before today's date. Please select today or a future date."

    return visit_date, None

def validate_phone_digits(phone, field_label="Phone Number"):
    """Ensures phone is provided and contains strictly 10 ASCII digits (no spaces or special characters)."""
    if not isinstance(phone, str) or phone == '':
        return f"{field_label} is compulsory."
    if not re.fullmatch(r'[0-9]{10}', phone):
        return f"Invalid {field_label}. Only 10 numeric digits (0-9) are allowed; spaces and special characters are not allowed."
    return None

def validate_user_phone(phone, exclude_user_id=None):
    """Validates strictly 10 ASCII digits (no spaces/special chars) and rejects duplicate phones across profiles."""
    phone_err = validate_phone_digits(phone, "Phone Number")
    if phone_err:
        return phone_err

    for model in (Student, Faculty, SecurityGuard):
        query = model.query.filter_by(phone=phone)
        if exclude_user_id is not None:
            query = query.filter(model.user_id != exclude_user_id)
        if query.first():
            return "This phone number is already registered in the system. Duplicate phone numbers are not allowed."

    return None

def is_prereg_locked(pre_reg):
    """
    Returns True if the pre-registration has been locked after security guard verification / entry,
    or if cancelled/expired. Locked records cannot be edited or modified.
    """
    if not pre_reg:
        return True
    if pre_reg.status in ('CHECKED_IN', 'INSIDE', 'EXITED', 'VERIFIED', 'CANCELLED', 'EXPIRED', 'REJECTED'):
        return True
    from app.models import AccessLog
    if AccessLog.query.filter_by(pre_registration_id=pre_reg.id).first() is not None:
        return True
    return False

def update_user_pre_registration(pre_reg_id, user, form_data):
    """
    Updates pre-registration details if not yet verified or recorded by security guards.
    Once a security guard verifies the visitor and records their entry, editing is permanently blocked.
    """
    pre = PreRegistration.query.get(pre_reg_id)
    if not pre:
        return False, "Pre-registration record not found."
    if pre.created_by_user_id != user.id:
        return False, "Access Denied: You can only edit your own pre-registrations."

    if is_prereg_locked(pre):
        return False, f"Locked: Pass {pre.reference_code} for {pre.visitor_name} has already been verified by security guards. All details are permanently locked and cannot be modified."

    visitor_name = (form_data.get('visitor_name') or '').strip()
    visitor_phone = (form_data.get('visitor_phone') or '').strip()
    category_id = form_data.get('category_id')
    relationship = (form_data.get('relationship') or '').strip()
    visit_date_str = form_data.get('visit_date')
    govt_id_type = (form_data.get('govt_id_type') or '').strip()
    govt_id_number = (form_data.get('govt_id_number') or '').strip().upper()
    has_vehicle_choice = (form_data.get('has_vehicle_choice') or '').strip()
    vehicle_number = (form_data.get('vehicle_number') or '').strip().upper()
    purpose = (form_data.get('purpose') or '').strip()

    if not visitor_name:
        return False, "Visitor full name is required."

    phone_err = validate_phone_digits(visitor_phone, "Visitor Phone Number")
    if phone_err:
        return False, phone_err

    visit_date, date_err = parse_valid_visit_date(visit_date_str)
    if date_err:
        return False, date_err

    if not category_id:
        return False, "Visitor category is required."

    selected_cat = VisitorCategory.query.get(category_id)
    if not selected_cat:
        return False, "Invalid visitor category selected."

    is_student = (getattr(user, 'role_name', None) == 'STUDENT') or (hasattr(user, 'role') and user.role and user.role.name == 'STUDENT')
    if is_student:
        allowed_student_cats = {'Parent / Guardian', 'Guest', 'Delivery - Courier', 'Delivery - Food'}
        if selected_cat.name not in allowed_student_cats:
            return False, "Students may only select Parent/Guardian, Guest, Food Delivery, or Courier Delivery."

    is_faculty = (getattr(user, 'role_name', None) == 'FACULTY') or (hasattr(user, 'role') and user.role and user.role.name == 'FACULTY')
    if is_faculty:
        allowed_faculty_cats = {'Parent / Guardian', 'Guest', 'Official Visitor', 'Delivery - Courier', 'Delivery - Food'}
        if selected_cat.name not in allowed_faculty_cats:
            return False, "Faculty may only select Parent/Guardian, Guest, Official Visitor, Food Delivery, or Courier Delivery."

    if not purpose:
        return False, "Purpose of visit is required."

    if govt_id_type in ['', 'None', 'NONE', '-- No Valid ID / None --']:
        govt_id_type = None
    if not govt_id_number:
        govt_id_number = None
    elif not govt_id_type:
        govt_id_type = "Valid ID"

    if has_vehicle_choice == 'no' or not vehicle_number:
        vehicle_number = None

    # Prevent duplicate active pre-registration for same host, phone, and visit_date
    existing_pre = PreRegistration.query.filter(
        PreRegistration.id != pre.id,
        PreRegistration.created_by_user_id == user.id,
        PreRegistration.visitor_phone == visitor_phone,
        PreRegistration.visit_date == visit_date,
        PreRegistration.status.in_(['PRE_REGISTERED', 'APPROVED', 'CHECKED_IN'])
    ).first()

    if existing_pre:
        return False, f"Notice: Another active pre-registration pass ({existing_pre.reference_code}) already exists for phone {visitor_phone} on {visit_date}."

    # Update pre-registration attributes
    pre.visitor_name = visitor_name
    pre.visitor_phone = visitor_phone
    pre.category_id = int(category_id) if str(category_id).isdigit() else pre.category_id
    pre.relationship = relationship
    pre.visit_date = visit_date
    pre.govt_id_type = govt_id_type
    pre.govt_id_number = govt_id_number
    pre.vehicle_number = vehicle_number
    pre.purpose = purpose

    db.session.commit()
    log_audit("PRE_REG_UPDATE", f"User {user.username} updated pre-registration {pre.reference_code} for {visitor_name}", user_id=user.id)
    return True, f"Pre-registration details for {pre.visitor_name} ({pre.reference_code}) updated successfully."

def delete_user_pre_registration(pre_reg_id, user):
    """Deletes a pre-registration created by user if it has not been approved by guard or checked in."""
    pre = PreRegistration.query.get(pre_reg_id)
    if not pre:
        return False, "Pre-registration record not found."
    if pre.created_by_user_id != user.id:
        return False, "Access Denied: You can only delete your own pre-registrations."
    if pre.status in ('APPROVED', 'VERIFIED'):
        return False, f"Cannot delete pass {pre.reference_code} because it has already been approved by Security Guard."
    if pre.status in ('CHECKED_IN', 'INSIDE', 'EXITED') or pre.access_logs.count() > 0:
        return False, f"Cannot delete pass {pre.reference_code} because the visitor has already checked in."

    ref_code = pre.reference_code
    visitor_name = pre.visitor_name
    db.session.delete(pre)
    db.session.commit()
    log_audit("PRE_REG_DELETE", f"User {user.username} deleted pre-registration {ref_code} ({visitor_name})", user_id=user.id)
    return True, f"Pre-registration {ref_code} for {visitor_name} has been deleted."

def check_blacklist(phone=None, govt_id=None, name=None):
    """Checks if visitor phone, govt ID, or name matches active blacklist."""
    query = BlacklistedVisitor.query.filter_by(status='ACTIVE')
    if phone:
        match = query.filter(BlacklistedVisitor.phone == phone).first()
        if match:
            return match
    if govt_id:
        match = query.filter(BlacklistedVisitor.govt_id_number == govt_id).first()
        if match:
            return match
    if name:
        match = query.filter(BlacklistedVisitor.name.ilike(f"%{name}%")).first()
        if match:
            return match
    return None

def find_member_by_id(college_id_or_employee_id):
    """Finds a Student, Faculty, or Security Guard member by normalized uppercase College/Employee ID, badge number, or username."""
    code_str = (college_id_or_employee_id or '').strip().upper()
    if not code_str:
        return None, None

    student = Student.query.filter_by(college_id_number=code_str).first()
    if student:
        return student, "STUDENT"

    faculty = Faculty.query.filter_by(employee_id=code_str).first()
    if faculty:
        return faculty, "FACULTY"

    guard = SecurityGuard.query.filter_by(badge_number=code_str).first()
    if guard:
        return guard, "GUARD"

    # Also resolve by User.username
    user = User.query.filter(User.username.ilike(code_str)).first()
    if user:
        if user.student_profile:
            return user.student_profile, "STUDENT"
        if user.faculty_profile:
            return user.faculty_profile, "FACULTY"
        if user.guard_profile:
            return user.guard_profile, "GUARD"

    return None, None


def resolve_active_host_member(host_id_str):
    """Validates an optional walk-in Host ID against active, approved CampusShield users."""
    code_str = (host_id_str or '').strip().upper()
    if not code_str:
        return None, None, None

    member, _member_type = find_member_by_id(code_str)
    if not member:
        return None, None, f"Invalid Host ID '{code_str}': No registered Student or Faculty found with this ID. Registration cancelled."

    if not member.user or not member.user.is_active or member.user.approval_status != 'APPROVED':
        return None, None, f"Host ID '{code_str}' ({member.full_name}) is not an active/approved CampusShield user. Registration cancelled."

    return member.user_id, member, None


def check_member_status(college_id_or_employee_id):
    """
    Checks Student, Faculty, or Guard Active/Inactive status by ID.
    IMPORTANT: Does NOT create or save any entry/exit log in the database.
    Returns: (is_allowed: bool, status_message: str, member_obj, member_type: str)
    """
    code_str = (college_id_or_employee_id or '').strip().upper()
    member, member_type = find_member_by_id(code_str)
    if member:
        is_active = bool(member.user and member.user.is_active and member.user.approval_status == 'APPROVED')
        if member_type == "STUDENT":
            label = "Student"
            audit_type = "STUDENT_ID_CHECK"
        elif member_type == "FACULTY":
            label = "Faculty"
            audit_type = "FACULTY_ID_CHECK"
        else:
            label = "Security Guard"
            audit_type = "GUARD_ID_CHECK"

        if is_active:
            msg = f"Active {label} – Entry Allowed"
            log_audit(audit_type, f"Checked {label} ID {code_str}: {msg}")
            return True, msg, member, member_type
        msg = f"Inactive {label} – Entry Denied"
        log_audit(audit_type, f"Checked {label} ID {code_str}: {msg}")
        return False, msg, member, member_type

    return False, f"College ID / Employee ID '{code_str}' not found in database.", None, None

def record_visitor_entry(visitor_data, gate_id, guard_id=None, pre_reg_code=None):
    """Registers visitor and logs entry in database with duplicate prevention."""
    phone = visitor_data.get('phone')
    govt_id = visitor_data.get('govt_id_number')
    name = visitor_data.get('full_name')

    phone_err = validate_phone_digits(phone, "Visitor Phone Number")
    if phone_err:
        return False, phone_err
    
    # 1. Blacklist Check
    bl_match = check_blacklist(phone=phone, govt_id=govt_id, name=name)
    if bl_match:
        log_audit("SECURITY_ALERT", f"Blacklisted visitor attempted entry: {name} (Reason: {bl_match.reason})")
        return False, f"SECURITY WARNING: Visitor is BLACKLISTED. Reason: {bl_match.reason}"

    # 2. Check if Pre-Registration is expired/cancelled or already checked in
    pre_reg = None
    if pre_reg_code:
        expire_past_pre_registrations()
        pre_reg = PreRegistration.query.filter_by(reference_code=pre_reg_code).first()
        if pre_reg:
            if pre_reg.status in ('CANCELLED', 'EXPIRED', 'REJECTED'):
                return False, f"Notice: Pre-registration pass ({pre_reg.reference_code}) is {pre_reg.status} (Visit Date: {pre_reg.visit_date}) and cannot be used for entry."
            if pre_reg.status == 'CHECKED_IN':
                existing_log = AccessLog.query.filter_by(pre_registration_id=pre_reg.id, status='INSIDE').first()
                if existing_log:
                    return False, f"Notice: Pre-registered visitor '{pre_reg.visitor_name}' ({pre_reg.reference_code}) has ALREADY checked in and is INSIDE campus."

    # Normalize extra_photos to JSON string if passed as a list
    extra_photos_raw = visitor_data.get('extra_photos')
    if isinstance(extra_photos_raw, list):
        extra_photos_json = json.dumps(extra_photos_raw) if extra_photos_raw else None
    elif isinstance(extra_photos_raw, str) and extra_photos_raw.strip():
        extra_photos_json = extra_photos_raw.strip()
    else:
        extra_photos_json = None

    # 3. Get or Create Visitor Record & Check if already INSIDE
    visitor = Visitor.query.filter_by(phone=phone).first() if phone else None
    if visitor:
        active_log = AccessLog.query.filter_by(visitor_id=visitor.id, status='INSIDE').first()
        if active_log:
            return False, f"Notice: Visitor '{visitor.full_name}' ({phone}) is ALREADY marked as INSIDE campus (Access Code: {active_log.access_id_code})."
        # Refresh current photos / vehicle details when returning visitor checks in again
        if visitor_data.get('photo_url'):
            visitor.photo_url = visitor_data.get('photo_url')
        if visitor_data.get('vehicle_photo_url'):
            visitor.vehicle_photo_url = visitor_data.get('vehicle_photo_url')
        if visitor_data.get('vehicle_number'):
            visitor.vehicle_number = visitor_data.get('vehicle_number')
        if extra_photos_json:
            visitor.extra_photos = extra_photos_json
    else:
        visitor = Visitor(
            full_name=name,
            phone=phone,
            address=visitor_data.get('address'),
            govt_id_type=visitor_data.get('govt_id_type'),
            govt_id_number=govt_id,
            photo_url=visitor_data.get('photo_url'),
            vehicle_number=visitor_data.get('vehicle_number'),
            vehicle_photo_url=visitor_data.get('vehicle_photo_url'),
            extra_photos=extra_photos_json
        )
        db.session.add(visitor)
        db.session.flush()

    if pre_reg:
        pre_reg.status = 'CHECKED_IN'

    access_code = generate_access_code()
    person_type = visitor_data.get('person_type', 'VISITOR')
    host_user_id = visitor_data.get('host_user_id')
    
    log = AccessLog(
        access_id_code=access_code,
        person_type=person_type,
        visitor_id=visitor.id,
        pre_registration_id=pre_reg.id if pre_reg else None,
        host_user_id=host_user_id,
        gate_id=gate_id,
        guard_id=guard_id,
        entry_time=datetime.utcnow(),
        status='INSIDE',
        verification_method='PRE_REG_CODE' if pre_reg else 'MANUAL_GUARD',
        notes=visitor_data.get('notes')
    )
    
    db.session.add(log)
    db.session.commit()
    
    log_audit("VISITOR_ENTRY", f"Visitor {visitor.full_name} entered via Gate #{gate_id}")
    
    if host_user_id:
        create_notification(
            recipient_user_id=host_user_id,
            title="Visitor Arrived at Gate",
            message=f"Your visitor {visitor.full_name} ({visitor.phone}) has arrived and checked in at the gate.",
            notif_type="ARRIVAL"
        )
        
    return True, log

def record_exit(access_log_id, exit_gate_id, exit_guard_id=None):
    """Logs exit for active visitor."""
    log = AccessLog.query.get(access_log_id)
    if not log or log.status != 'INSIDE':
        return False, "Active entry log not found or already exited."
        
    now = datetime.utcnow()
    if log.entry_time and now < log.entry_time:
        return False, "Exit time cannot precede entry time."
        
    log.exit_time = now
    log.exit_gate_id = exit_gate_id
    log.exit_guard_id = exit_guard_id
    log.status = 'EXITED'
    log.calculate_duration()
    
    db.session.commit()
    log_audit("VISITOR_EXIT", f"Visitor log {log.access_id_code} checked out at Gate #{exit_gate_id} (Duration: {log.duration_minutes} mins)")
    return True, log
