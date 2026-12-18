import random
from datetime import datetime
from functools import wraps
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db
from app.models import Faculty, VisitorCategory, PreRegistration, AccessLog, Notification
from app.services import (
    log_audit, create_notification, expire_past_pre_registrations,
    parse_valid_visit_date, validate_phone_digits, delete_user_pre_registration,
    is_prereg_locked, update_user_pre_registration
)

faculty_bp = Blueprint('faculty', __name__, url_prefix='/faculty')

FACULTY_ALLOWED_CATEGORY_NAMES = [
    'Parent / Guardian',
    'Guest',
    'Official Visitor',
    'Delivery - Courier',
    'Delivery - Food'
]

def get_faculty_allowed_categories():
    """Returns only categories authorized for faculty pre-registration (including Official Visitor)."""
    cats = VisitorCategory.query.filter(VisitorCategory.name.in_(FACULTY_ALLOWED_CATEGORY_NAMES)).all()
    return sorted(
        cats,
        key=lambda c: FACULTY_ALLOWED_CATEGORY_NAMES.index(c.name) if c.name in FACULTY_ALLOWED_CATEGORY_NAMES else 99
    )

def faculty_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role_name != 'FACULTY':
            flash('Access Denied: Faculty portal login required.', 'danger')
            return redirect(url_for('auth.index'))
        return f(*args, **kwargs)
    return decorated_function

@faculty_bp.route('/dashboard')
@login_required
@faculty_required
def dashboard():
    expire_past_pre_registrations()
    faculty = Faculty.query.filter_by(user_id=current_user.id).first_or_404()
    pre_regs = PreRegistration.query.filter_by(created_by_user_id=current_user.id).order_by(PreRegistration.created_at.desc()).all()
    visitor_history = AccessLog.query.filter(
        (AccessLog.host_user_id == current_user.id) |
        (AccessLog.pre_registration.has(PreRegistration.created_by_user_id == current_user.id))
    ).order_by(AccessLog.entry_time.desc()).all()
    notifications = Notification.query.filter_by(recipient_user_id=current_user.id).order_by(Notification.created_at.desc()).limit(10).all()
    categories = VisitorCategory.query.all()
    
    return render_template('faculty/dashboard.html',
                           faculty=faculty,
                           pre_regs=pre_regs,
                           visitor_history=visitor_history,
                           notifications=notifications,
                           categories=categories)

@faculty_bp.route('/pre-register', methods=['GET', 'POST'])
@login_required
@faculty_required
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

        phone_err = validate_phone_digits(visitor_phone, "Guest Phone Number")
        if phone_err:
            flash(phone_err, "danger")
            return redirect(url_for('faculty.pre_register'))
        
        visit_date, date_err = parse_valid_visit_date(visit_date_str)
        if date_err:
            flash(date_err, "danger")
            return redirect(url_for('faculty.pre_register'))

        # Validate faculty-allowed category (Parent/Guardian, Guest, Official Visitor, Delivery)
        if not category_id:
            flash("Please select a visitor category.", "danger")
            return redirect(url_for('faculty.pre_register'))

        selected_cat = VisitorCategory.query.get(category_id)
        if not selected_cat or selected_cat.name not in FACULTY_ALLOWED_CATEGORY_NAMES:
            flash("Invalid category selected. Faculty may only pre-register Parents/Guardians, Guests, Official Visitors, Food Delivery, or Courier Delivery.", "danger")
            return redirect(url_for('faculty.pre_register'))
            
        # Prevent duplicate pre-registration for same host, phone, and visit date
        existing_pre = PreRegistration.query.filter_by(
            created_by_user_id=current_user.id,
            visitor_phone=visitor_phone,
            visit_date=visit_date
        ).filter(PreRegistration.status.in_(['PRE_REGISTERED', 'APPROVED', 'CHECKED_IN'])).first()
        
        if existing_pre:
            flash(f"Notice: A pre-registration pass for {visitor_name} ({visitor_phone}) on {visit_date} already exists! Reference Code: {existing_pre.reference_code}", "warning")
            return redirect(url_for('faculty.dashboard'))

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
        
        log_audit("PRE_REG_CREATE", f"Faculty {current_user.username} pre-registered guest {visitor_name} (Code: {ref_code})")
        create_notification(
            recipient_user_id=current_user.id,
            title="Guest Pre-Registration Confirmed",
            message=f"Pre-registration for {visitor_name} created successfully. Unique Reference Code: {ref_code}.",
            notif_type="PRE_REG"
        )
        
        flash(f"Guest pre-registration submitted! Reference Code: {ref_code}", "success")
        return redirect(url_for('faculty.dashboard'))
        
    categories = get_faculty_allowed_categories()
    today_date = datetime.now().date().strftime('%Y-%m-%d')
    return render_template('faculty/pre_register.html', categories=categories, today_date=today_date)

@faculty_bp.route('/edit-prereg/<int:pre_id>', methods=['GET', 'POST'])
@login_required
@faculty_required
def edit_prereg(pre_id):
    expire_past_pre_registrations()
    pre = PreRegistration.query.get_or_404(pre_id)
    if pre.created_by_user_id != current_user.id:
        flash("Access Denied: You can only edit your own pre-registrations.", "danger")
        return redirect(url_for('faculty.dashboard'))

    if is_prereg_locked(pre):
        flash(f"Pass {pre.reference_code} for {pre.visitor_name} is locked: Visitor entry has already been verified and recorded by security guards. Details can no longer be modified.", "warning")
        return redirect(url_for('faculty.dashboard'))

    if request.method == 'POST':
        ok, msg = update_user_pre_registration(pre_id, current_user, request.form)
        if ok:
            flash(msg, "success")
            return redirect(url_for('faculty.dashboard'))
        flash(msg, "danger")

    categories = get_faculty_allowed_categories()
    today_date = datetime.now().date().strftime('%Y-%m-%d')
    return render_template('faculty/edit_prereg.html', pre=pre, categories=categories, today_date=today_date)

@faculty_bp.route('/delete-prereg/<int:pre_id>', methods=['POST'])
@login_required
@faculty_required
def delete_prereg(pre_id):
    ok, msg = delete_user_pre_registration(pre_id, current_user)
    flash(msg, "success" if ok else "danger")
    return redirect(url_for('faculty.dashboard'))
