import random
from datetime import datetime
from functools import wraps
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db
from app.models import Student, VisitorCategory, PreRegistration, AccessLog, Notification
from app.services import (
    log_audit, create_notification, expire_past_pre_registrations,
    parse_valid_visit_date, validate_phone_digits, delete_user_pre_registration,
    is_prereg_locked, update_user_pre_registration
)

student_bp = Blueprint('student', __name__, url_prefix='/student')

STUDENT_ALLOWED_CATEGORY_NAMES = [
    'Parent / Guardian',
    'Guest',
    'Delivery - Courier',
    'Delivery - Food'
]

def get_student_allowed_categories():
    """Returns only categories authorized for student pre-registration."""
    cats = VisitorCategory.query.filter(VisitorCategory.name.in_(STUDENT_ALLOWED_CATEGORY_NAMES)).all()
    return sorted(
        cats,
        key=lambda c: STUDENT_ALLOWED_CATEGORY_NAMES.index(c.name) if c.name in STUDENT_ALLOWED_CATEGORY_NAMES else 99
    )

def student_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role_name != 'STUDENT':
            flash('Access Denied: Student portal login required.', 'danger')
            return redirect(url_for('auth.index'))
        return f(*args, **kwargs)
    return decorated_function

@student_bp.route('/dashboard')
@login_required
@student_required
def dashboard():
    expire_past_pre_registrations()
    student = Student.query.filter_by(user_id=current_user.id).first_or_404()
    pre_regs = PreRegistration.query.filter_by(created_by_user_id=current_user.id).order_by(PreRegistration.created_at.desc()).all()
    visitor_history = AccessLog.query.filter(
        (AccessLog.host_user_id == current_user.id) |
        (AccessLog.pre_registration.has(PreRegistration.created_by_user_id == current_user.id))
    ).order_by(AccessLog.entry_time.desc()).all()
    notifications = Notification.query.filter_by(recipient_user_id=current_user.id).order_by(Notification.created_at.desc()).limit(10).all()
    categories = VisitorCategory.query.filter_by(type_group='VISITOR').all()
    
    return render_template('student/dashboard.html',
                           student=student,
                           pre_regs=pre_regs,
                           visitor_history=visitor_history,
                           notifications=notifications,
                           categories=categories)

@student_bp.route('/pre-register', methods=['GET', 'POST'])
@login_required
@student_required
def pre_register():
    expire_past_pre_registrations()
    if request.method == 'POST':
        visitor_name = request.form.get('visitor_name', '').strip()
        visitor_phone = request.form.get('visitor_phone', '')
        govt_id_type = request.form.get('govt_id_type', '').strip()
        govt_id_number = request.form.get('govt_id_number', '').strip()
        has_vehicle_choice = request.form.get('has_vehicle_choice', '').strip()
        vehicle_number = request.form.get('vehicle_number', '').strip().upper()
        photo_url = request.form.get('photo_url', '').strip()
        category_id = request.form.get('category_id')
        relationship = request.form.get('relationship', '').strip()
        purpose = request.form.get('purpose', '').strip()
        visit_date_str = request.form.get('visit_date')

        if govt_id_type in ['', 'None', 'NONE', '-- No Valid ID / None --']:
            govt_id_type = None
        if not govt_id_number:
            govt_id_number = None
        elif not govt_id_type:
            govt_id_type = "Valid ID"

        if has_vehicle_choice == 'no' or not vehicle_number:
            vehicle_number = None

        phone_err = validate_phone_digits(visitor_phone, "Visitor Phone Number")
        if phone_err:
            flash(phone_err, "danger")
            return redirect(url_for('student.pre_register'))
        
        visit_date, date_err = parse_valid_visit_date(visit_date_str)
        if date_err:
            flash(date_err, "danger")
            return redirect(url_for('student.pre_register'))

        # Validate student-allowed category
        if not category_id:
            flash("Please select a visitor category.", "danger")
            return redirect(url_for('student.pre_register'))

        selected_cat = VisitorCategory.query.get(category_id)
        if not selected_cat or selected_cat.name not in STUDENT_ALLOWED_CATEGORY_NAMES:
            flash("Invalid category selected. Students may only pre-register Parents/Guardians, Guests, Food Delivery, or Courier Delivery.", "danger")
            return redirect(url_for('student.pre_register'))

        # Prevent duplicate pre-registration for same host, phone, and visit date
        existing_pre = PreRegistration.query.filter_by(
            created_by_user_id=current_user.id,
            visitor_phone=visitor_phone,
            visit_date=visit_date
        ).filter(PreRegistration.status.in_(['PRE_REGISTERED', 'APPROVED', 'CHECKED_IN'])).first()
        
        if existing_pre:
            flash(f"Notice: A pre-registration pass for {visitor_name} ({visitor_phone}) on {visit_date} already exists! Reference Code: {existing_pre.reference_code}", "warning")
            return redirect(url_for('student.dashboard'))
            
        ref_code = f"PR-{random.randint(100000, 999999)}"
        
        pre_reg = PreRegistration(
            reference_code=ref_code,
            created_by_user_id=current_user.id,
            visitor_name=visitor_name,
            visitor_phone=visitor_phone,
            govt_id_type=govt_id_type,
            govt_id_number=govt_id_number,
            vehicle_number=vehicle_number,
            photo_url=photo_url,
            category_id=category_id,
            relationship=relationship,
            purpose=purpose,
            visit_date=visit_date,
            status='PRE_REGISTERED'
        )
        
        db.session.add(pre_reg)
        db.session.commit()
        
        log_audit("PRE_REG_CREATE", f"Student {current_user.username} pre-registered {visitor_name} (Code: {ref_code})")
        create_notification(
            recipient_user_id=current_user.id,
            title="Visitor Pre-Registration Confirmed",
            message=f"Pre-registration for {visitor_name} created successfully. Unique Reference Code: {ref_code}.",
            notif_type="PRE_REG"
        )
        
        flash(f"Visitor Pre-registration created successfully! Reference Code: {ref_code}", "success")
        return redirect(url_for('student.dashboard'))
        
    categories = get_student_allowed_categories()
    today_date = datetime.now().date().strftime('%Y-%m-%d')
    return render_template('student/pre_register.html', categories=categories, today_date=today_date)

@student_bp.route('/edit-prereg/<int:pre_id>', methods=['GET', 'POST'])
@login_required
@student_required
def edit_prereg(pre_id):
    expire_past_pre_registrations()
    pre = PreRegistration.query.get_or_404(pre_id)
    if pre.created_by_user_id != current_user.id:
        flash("Access Denied: You can only edit your own pre-registrations.", "danger")
        return redirect(url_for('student.dashboard'))

    if is_prereg_locked(pre):
        flash(f"Pass {pre.reference_code} for {pre.visitor_name} is locked: Visitor entry has already been verified and recorded by security guards. Details can no longer be modified.", "warning")
        return redirect(url_for('student.dashboard'))

    if request.method == 'POST':
        ok, msg = update_user_pre_registration(pre_id, current_user, request.form)
        if ok:
            flash(msg, "success")
            return redirect(url_for('student.dashboard'))
        flash(msg, "danger")

    categories = get_student_allowed_categories()
    if pre.category and pre.category not in categories:
        categories.append(pre.category)
    today_date = datetime.now().date().strftime('%Y-%m-%d')
    return render_template('student/edit_prereg.html', pre=pre, categories=categories, today_date=today_date)

@student_bp.route('/delete-prereg/<int:pre_id>', methods=['POST'])
@login_required
@student_required
def delete_prereg(pre_id):
    ok, msg = delete_user_pre_registration(pre_id, current_user)
    flash(msg, "success" if ok else "danger")
    return redirect(url_for('student.dashboard'))
