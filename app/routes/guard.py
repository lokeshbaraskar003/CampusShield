import os
import uuid
import base64
from datetime import datetime
from functools import wraps
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, current_app
from flask_login import login_required, current_user
from app import db
from app.models import (
    Student, Faculty, SecurityGuard, Gate, Visitor, VisitorCategory, PreRegistration, AccessLog, BlacklistedVisitor
)
from app.services import check_member_status, resolve_active_host_member, record_visitor_entry, record_exit, check_blacklist, log_audit, expire_past_pre_registrations

guard_bp = Blueprint('guard', __name__, url_prefix='/guard')

def guard_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role_name not in ['GUARD', 'ADMIN']:
            flash('Access Denied: Security Guard permissions required.', 'danger')
            return redirect(url_for('auth.index'))
        return f(*args, **kwargs)
    return decorated_function

def get_guard_gate_id():
    if current_user.role_name == 'GUARD' and current_user.guard_profile and current_user.guard_profile.assigned_gate_id:
        return current_user.guard_profile.assigned_gate_id
    first_gate = Gate.query.filter_by(is_active=True).first()
    return first_gate.id if first_gate else 1


def get_current_guard_id():
    """Returns the SecurityGuard profile ID for the active user, auto-creating one for GUARD accounts if missing."""
    if not current_user.is_authenticated:
        return None
    if current_user.guard_profile:
        return current_user.guard_profile.id
    if current_user.role_name == 'GUARD':
        profile = SecurityGuard(
            user_id=current_user.id,
            badge_number=current_user.username.upper(),
            first_name=current_user.username,
            last_name='Guard',
            assigned_gate_id=get_guard_gate_id(),
            phone=f"900000{current_user.id:04d}"
        )
        db.session.add(profile)
        db.session.commit()
        return profile.id
    return None

def _get_visitor_logs_with_status(default_status='ALL', limit=200):
    """Returns filtered AccessLog entries along with shared All / Still Inside / Exited counts."""
    status_filter = request.args.get('status', default_status).strip().upper()
    if status_filter not in ('ALL', 'INSIDE', 'EXITED'):
        status_filter = default_status

    query = AccessLog.query
    if status_filter in ('INSIDE', 'EXITED'):
        query = query.filter(AccessLog.status == status_filter)

    logs = query.order_by(AccessLog.entry_time.desc()).limit(limit).all()
    total_count = AccessLog.query.count()
    inside_count = AccessLog.query.filter_by(status='INSIDE').count()
    exited_count = AccessLog.query.filter_by(status='EXITED').count()
    return logs, status_filter, total_count, inside_count, exited_count


@guard_bp.route('/dashboard')
@login_required
@guard_required
def dashboard():
    if current_user.role_name == 'ADMIN':
        return redirect(url_for('admin.dashboard'))
    expire_past_pre_registrations()
    gate_id = get_guard_gate_id()
    current_guard_id = get_current_guard_id()
    
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    entries_today = AccessLog.query.filter(AccessLog.entry_time >= today_start).count()
    exits_today = AccessLog.query.filter(AccessLog.exit_time >= today_start).count()
    expected_today = PreRegistration.query.filter_by(visit_date=today_start.date(), status='PRE_REGISTERED').count()
    
    recent_entries, status_filter, total_count, inside_count, exited_count = _get_visitor_logs_with_status(
        default_status='ALL', limit=30
    )
    categories = VisitorCategory.query.all()
    gates = Gate.query.filter_by(is_active=True).all()
    current_gate = db.session.get(Gate, gate_id) if gate_id else (gates[0] if gates else None)
    
    return render_template('guard/dashboard.html',
                           active_inside_count=inside_count,
                           entries_today=entries_today,
                           exits_today=exits_today,
                           expected_today=expected_today,
                           recent_entries=recent_entries,
                           status_filter=status_filter,
                           total_count=total_count,
                           inside_count=inside_count,
                           exited_count=exited_count,
                           categories=categories,
                           gates=gates,
                           current_gate_id=gate_id,
                           current_gate=current_gate,
                           current_guard_id=current_guard_id)

@guard_bp.route('/verify-member', methods=['GET', 'POST'])
@login_required
@guard_required
def verify_member():
    student = None
    faculty = None
    guard_member = None
    searched_id = None
    is_allowed = None
    status_msg = None
    member_type = None
    
    if request.method == 'POST':
        searched_id = request.form.get('college_id', '').strip().upper()
        if searched_id:
            is_allowed, status_msg, member_obj, member_type = check_member_status(searched_id)
            if member_type == 'STUDENT':
                student = member_obj
            elif member_type == 'FACULTY':
                faculty = member_obj
            elif member_type == 'GUARD':
                guard_member = member_obj
            else:
                flash(status_msg, "danger")

    gates = Gate.query.filter_by(is_active=True).all()
    return render_template('guard/verify_member.html',
                           student=student,
                           faculty=faculty,
                           guard_member=guard_member,
                           searched_id=searched_id,
                           is_allowed=is_allowed,
                           status_msg=status_msg,
                           member_type=member_type,
                           gates=gates,
                           current_gate_id=get_guard_gate_id())

@guard_bp.route('/verify-visitor', methods=['GET', 'POST'])
@login_required
@guard_required
def verify_visitor():
    expire_past_pre_registrations()
    query_str = request.args.get('search', '').strip() or request.form.get('search', '').strip()
    pre_reg = None
    visitor = None
    bl_match = None
    warnings = []
    
    if query_str:
        # Strip potential QR code prefix
        if query_str.startswith('CAMPUSSHIELD:QR:'):
            query_str = query_str.replace('CAMPUSSHIELD:QR:', '').strip()
            
        pre_reg = PreRegistration.query.filter(
            (PreRegistration.reference_code.ilike(f"%{query_str}%")) |
            (PreRegistration.visitor_phone == query_str) |
            (PreRegistration.visitor_name.ilike(f"%{query_str}%"))
        ).first()
        
        if not pre_reg:
            visitor = Visitor.query.filter(
                (Visitor.phone == query_str) |
                (Visitor.full_name.ilike(f"%{query_str}%")) |
                (Visitor.govt_id_number == query_str) |
                (Visitor.vehicle_number == query_str)
            ).first()
            
        # Check Blacklist
        check_name = pre_reg.visitor_name if pre_reg else (visitor.full_name if visitor else query_str)
        check_phone = pre_reg.visitor_phone if pre_reg else (visitor.phone if visitor else query_str)
        check_govt = pre_reg.govt_id_number if pre_reg else (visitor.govt_id_number if visitor else None)
        
        bl_match = check_blacklist(phone=check_phone, govt_id=check_govt, name=check_name)
        if bl_match:
            warnings.append(f"CRITICAL SECURITY WARNING: Visitor is BLACKLISTED! Reason: {bl_match.reason}")

        if pre_reg and pre_reg.status == 'CHECKED_IN':
            warnings.append("NOTICE: Visitor is already marked as CHECKED IN / INSIDE campus.")
        elif pre_reg and pre_reg.status in ('CANCELLED', 'EXPIRED', 'REJECTED'):
            warnings.append(f"WARNING: Pre-registration has been {pre_reg.status} (Visit Date: {pre_reg.visit_date}).")

    active_log = None
    if pre_reg:
        active_log = AccessLog.query.filter_by(pre_registration_id=pre_reg.id, status='INSIDE').first()
    if not active_log and visitor:
        active_log = AccessLog.query.filter_by(visitor_id=visitor.id, status='INSIDE').first()

    gates = Gate.query.filter_by(is_active=True).all()
    return render_template('guard/verify_visitor.html',
                           pre_reg=pre_reg,
                           visitor=visitor,
                           active_log=active_log,
                           query_str=query_str,
                           bl_match=bl_match,
                           warnings=warnings,
                           gates=gates,
                           current_gate_id=get_guard_gate_id())

def _visitor_upload_dir():
    upload_dir = os.path.join(current_app.root_path, 'static', 'uploads', 'visitors')
    os.makedirs(upload_dir, exist_ok=True)
    return upload_dir


def _save_base64_visitor_image(data_url, prefix):
    if not data_url or not data_url.startswith('data:image') or ',' not in data_url:
        return None
    try:
        header, encoded = data_url.split(',', 1)
        mime_part = header.split(';')[0].lower()
        ext = 'png' if 'png' in mime_part else ('webp' if 'webp' in mime_part else 'jpg')
        img_bytes = base64.b64decode(encoded)
        if not img_bytes:
            return None
        fname = f"{prefix}_{uuid.uuid4().hex[:10]}.{ext}"
        fpath = os.path.join(_visitor_upload_dir(), fname)
        with open(fpath, 'wb') as f:
            f.write(img_bytes)
        return url_for('static', filename=f'uploads/visitors/{fname}')
    except Exception as e:
        current_app.logger.error(f"Error saving visitor camera photo: {e}")
        return None


def _has_uploaded_storage_files():
    for field_name in request.files:
        for f in request.files.getlist(field_name):
            if f and f.filename:
                return True
    return False


def _render_walkin_form(form_data=None):
    categories = VisitorCategory.query.all()
    gates = Gate.query.filter_by(is_active=True).all()
    return render_template(
        'guard/register_visitor.html',
        categories=categories,
        gates=gates,
        current_gate_id=get_guard_gate_id(),
        form_data=form_data or {}
    )


@guard_bp.route('/register-visitor', methods=['GET', 'POST'])
@login_required
@guard_required
def register_visitor():
    if request.method == 'POST':
        form_data = request.form
        if _has_uploaded_storage_files():
            flash("Security Policy: Walk-in photos must be captured using the live camera only — file uploads from storage are not permitted.", "danger")
            return redirect(url_for('guard.register_visitor'))

        host_id_str = request.form.get('host_college_id', '').strip().upper()
        host_user_id, _host_member, host_err = resolve_active_host_member(host_id_str)
        if host_err:
            flash(host_err, "danger")
            return _render_walkin_form(form_data)

        person_photo_raw = request.form.get('photo_url', '').strip()
        vehicle_photo_raw = request.form.get('vehicle_photo_data', '').strip()
        person_photo_url = _save_base64_visitor_image(person_photo_raw, 'person')
        if not person_photo_url:
            flash("Person Current Photo is compulsory for walk-in registration. Please capture the visitor's live photo before registering.", "danger")
            return _render_walkin_form(form_data)

        vehicle_photo_url = _save_base64_visitor_image(vehicle_photo_raw, 'vehicle')

        extra_photos = []
        for cam_extra in request.form.getlist('extra_photo_data'):
            saved_cam = _save_base64_visitor_image(cam_extra.strip(), 'extra')
            if saved_cam:
                extra_photos.append(saved_cam)

        v_data = {
            'full_name': request.form.get('full_name', '').strip(),
            'phone': request.form.get('phone', ''),
            'address': request.form.get('address', '').strip(),
            'govt_id_type': request.form.get('govt_id_type', '').strip(),
            'govt_id_number': request.form.get('govt_id_number', '').strip().upper(),
            'photo_url': person_photo_url,
            'vehicle_number': request.form.get('vehicle_number', '').strip().upper(),
            'vehicle_photo_url': vehicle_photo_url,
            'extra_photos': extra_photos,
            'person_type': request.form.get('person_type', 'VISITOR'),
            'notes': request.form.get('purpose', '').strip()
        }
        if host_user_id:
            v_data['host_user_id'] = host_user_id

        gate_id = request.form.get('gate_id') or get_guard_gate_id()
        guard_id = get_current_guard_id()

        success, result = record_visitor_entry(v_data, gate_id, guard_id=guard_id)
        if success:
            flash(f"Visitor Entry Approved! Access Log: {result.access_id_code}", "success")
            return redirect(url_for('guard.dashboard'))
        flash(result, "danger")
        return _render_walkin_form(form_data)

    return _render_walkin_form()

@guard_bp.route('/pre-registrations')
@login_required
@guard_required
def pre_registrations():
    expire_past_pre_registrations()
    code_query = request.args.get('code', '').strip()
    pre_regs = []
    if code_query:
        if code_query.startswith('CAMPUSSHIELD:QR:'):
            code_query = code_query.replace('CAMPUSSHIELD:QR:', '').strip()
        pre_regs = PreRegistration.query.filter(
            (PreRegistration.reference_code.ilike(f"%{code_query}%")) |
            (PreRegistration.visitor_phone.ilike(f"%{code_query}%")) |
            (PreRegistration.visitor_name.ilike(f"%{code_query}%"))
        ).all()
    else:
        pre_regs = PreRegistration.query.filter(PreRegistration.status.in_(['PRE_REGISTERED', 'APPROVED'])).order_by(PreRegistration.created_at.desc()).all()
        
    return render_template('guard/pre_registrations.html', pre_regs=pre_regs, code_query=code_query)

@guard_bp.route('/checkin-prereg/<int:pre_id>', methods=['POST'])
@login_required
@guard_required
def checkin_prereg(pre_id):
    pre = PreRegistration.query.get_or_404(pre_id)
    v_data = {
        'full_name': pre.visitor_name,
        'phone': pre.visitor_phone,
        'govt_id_type': pre.govt_id_type,
        'govt_id_number': pre.govt_id_number,
        'vehicle_number': pre.vehicle_number,
        'photo_url': pre.photo_url,
        'person_type': 'VISITOR',
        'host_user_id': pre.created_by_user_id,
        'notes': f"Pre-Reg ({pre.reference_code}): {pre.purpose}"
    }
    gate_id = request.form.get('gate_id') or get_guard_gate_id()
    guard_id = get_current_guard_id()
    
    success, result = record_visitor_entry(v_data, gate_id, guard_id=guard_id, pre_reg_code=pre.reference_code)
    if success:
        flash(f"Pre-Registered Visitor Checked-in! Access Log: {result.access_id_code}", "success")
    else:
        flash(result, "danger")
    return redirect(url_for('guard.dashboard'))

@guard_bp.route('/active-inside')
@login_required
@guard_required
def active_inside():
    active_list, status_filter, total_count, inside_count, exited_count = _get_visitor_logs_with_status(
        default_status='INSIDE', limit=200
    )
    gates = Gate.query.filter_by(is_active=True).all()
    return render_template(
        'guard/active_inside.html',
        active_list=active_list,
        gates=gates,
        status_filter=status_filter,
        total_count=total_count,
        inside_count=inside_count,
        exited_count=exited_count,
        current_gate_id=get_guard_gate_id(),
        current_guard_id=get_current_guard_id()
    )


def find_visitor_log_for_exit(query_str):
    """
    Looks up an active visitor log for exit processing by passcode (PR-XXXXXX),
    access log code (LOG-XXXXXX), mobile number, name, or vehicle number.
    Returns (log, status, pre_reg):
      - (log, 'INSIDE', None) if active visitor is inside campus
      - (log, 'EXITED', None) if visitor already checked out
      - (None, 'NOT_CHECKED_IN', pre_reg) if visitor is pre-registered but not checked in
      - (None, 'NOT_FOUND', None) if no matching record exists
    """
    if not query_str:
        return None, None, None

    query_str = query_str.strip()
    if query_str.startswith('CAMPUSSHIELD:QR:'):
        query_str = query_str.replace('CAMPUSSHIELD:QR:', '').strip()

    raw_query = query_str

    # Priority 1: Check active inside visitors
    inside_logs = AccessLog.query.filter_by(status='INSIDE')

    # A. Direct AccessLog.access_id_code (e.g. LOG-849201 or 849201)
    log = inside_logs.filter(
        (AccessLog.access_id_code.ilike(f"%{raw_query}%"))
    ).first()

    # B. Pre-registration reference code (e.g. PR-849201) or visitor phone / name
    if not log:
        log = inside_logs.join(AccessLog.pre_registration).filter(
            (PreRegistration.reference_code.ilike(f"%{raw_query}%")) |
            (PreRegistration.visitor_phone == raw_query) |
            (PreRegistration.visitor_name.ilike(f"%{raw_query}%"))
        ).first()

    # C. Visitor phone, full name, vehicle number, govt ID number
    if not log:
        log = inside_logs.join(AccessLog.visitor).filter(
            (Visitor.phone == raw_query) |
            (Visitor.full_name.ilike(f"%{raw_query}%")) |
            (Visitor.vehicle_number == raw_query) |
            (Visitor.govt_id_number == raw_query)
        ).first()

    if log:
        return log, 'INSIDE', None

    # Priority 2: Check past logs if visitor already exited
    past_log = AccessLog.query.filter(
        (AccessLog.access_id_code.ilike(f"%{raw_query}%"))
    ).order_by(AccessLog.entry_time.desc()).first()

    if not past_log:
        past_log = AccessLog.query.join(AccessLog.pre_registration).filter(
            (PreRegistration.reference_code.ilike(f"%{raw_query}%")) |
            (PreRegistration.visitor_phone == raw_query) |
            (PreRegistration.visitor_name.ilike(f"%{raw_query}%"))
        ).order_by(AccessLog.entry_time.desc()).first()

    if not past_log:
        past_log = AccessLog.query.join(AccessLog.visitor).filter(
            (Visitor.phone == raw_query) |
            (Visitor.full_name.ilike(f"%{raw_query}%")) |
            (Visitor.vehicle_number == raw_query) |
            (Visitor.govt_id_number == raw_query)
        ).order_by(AccessLog.entry_time.desc()).first()

    if past_log:
        return past_log, past_log.status, None

    # Priority 3: Check if there is an un-checked-in pre-registration
    pre = PreRegistration.query.filter(
        (PreRegistration.reference_code.ilike(f"%{raw_query}%")) |
        (PreRegistration.visitor_phone == raw_query) |
        (PreRegistration.visitor_name.ilike(f"%{raw_query}%"))
    ).order_by(PreRegistration.created_at.desc()).first()

    if pre:
        return None, 'NOT_CHECKED_IN', pre

    return None, 'NOT_FOUND', None


@guard_bp.route('/exit-by-passcode', methods=['GET', 'POST'])
@login_required
@guard_required
def exit_by_passcode():
    expire_past_pre_registrations()
    query_str = (request.args.get('passcode') or request.form.get('passcode') or
                 request.args.get('search') or request.form.get('search') or '').strip()

    log = None
    search_status = None
    pre_reg = None
    elapsed_minutes = None

    if query_str:
        log, search_status, pre_reg = find_visitor_log_for_exit(query_str)
        if log and log.entry_time:
            now = datetime.utcnow()
            if log.exit_time:
                elapsed_minutes = log.duration_minutes
            else:
                elapsed_minutes = max(0, int((now - log.entry_time).total_seconds() / 60))

    gates = Gate.query.filter_by(is_active=True).all()
    current_gate_id = get_guard_gate_id()
    current_guard_id = get_current_guard_id()

    context = {
        'query_str': query_str,
        'log': log,
        'search_status': search_status,
        'pre_reg': pre_reg,
        'elapsed_minutes': elapsed_minutes,
        'gates': gates,
        'current_gate_id': current_gate_id,
        'current_guard_id': current_guard_id,
        'next_target': 'dashboard'
    }

    if request.args.get('partial') == '1' or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return render_template('guard/_exit_search_result.html', **context)

    return render_template('guard/exit_by_passcode.html', **context)


@guard_bp.route('/record-exit/<int:log_id>', methods=['POST'])
@login_required
@guard_required
def process_exit(log_id):
    if current_user.role_name != 'GUARD':
        flash('Access Denied: Exit recording can only be performed by Security Guards at campus gates.', 'danger')
        next_target = request.form.get('next', '').strip()
        if next_target == 'entry_logs':
            return redirect(url_for('guard.entry_logs'))
        if next_target == 'active_inside':
            return redirect(url_for('guard.active_inside'))
        return redirect(url_for('admin.dashboard' if current_user.role_name == 'ADMIN' else 'auth.index'))

    raw_gate_id = request.form.get('exit_gate_id', '').strip()
    exit_gate_id = int(raw_gate_id) if raw_gate_id.isdigit() else get_guard_gate_id()
    guard_id = get_current_guard_id()
    
    success, result = record_exit(log_id, exit_gate_id, exit_guard_id=guard_id)
    if success:
        exit_gate_name = result.exit_gate.name if result.exit_gate else f"Gate #{exit_gate_id}"
        flash(f"Visitor Exit Recorded for {result.person_display_name} via {exit_gate_name}. Duration: {result.duration_minutes} minutes.", "info")
    else:
        flash(result, "danger")

    next_target = request.form.get('next', '').strip()
    if next_target in ('entry_logs', 'dashboard', 'active_inside', 'verify_visitor', 'exit_by_passcode'):
        return redirect(url_for(f'guard.{next_target}'))
    return redirect(url_for('guard.dashboard'))

@guard_bp.route('/entry-logs')
@login_required
@guard_required
def entry_logs():
    current_guard_id = get_current_guard_id()
    current_gate_id = get_guard_gate_id()
    logs, status_filter, total_count, inside_count, exited_count = _get_visitor_logs_with_status(
        default_status='ALL', limit=200
    )
    gates = Gate.query.filter_by(is_active=True).all()

    return render_template(
        'guard/entry_logs.html',
        logs=logs,
        gates=gates,
        current_gate_id=current_gate_id,
        current_guard_id=current_guard_id,
        status_filter=status_filter,
        total_count=total_count,
        inside_count=inside_count,
        exited_count=exited_count
    )


@guard_bp.route('/visitor-log/<int:log_id>')
@login_required
@guard_required
def visitor_log_detail(log_id):
    """Returns full visitor, photo, host, pre-registration, entry, and exit details for a clicked row."""
    log = AccessLog.query.get_or_404(log_id)
    visitor = log.visitor
    pre_reg = log.pre_registration
    host_user = log.resolved_host_user
    gates = Gate.query.filter_by(is_active=True).all()
    next_target = request.args.get('next', 'dashboard').strip()
    if next_target not in ('dashboard', 'entry_logs', 'active_inside', 'admin_dashboard'):
        next_target = 'admin_dashboard' if current_user.role_name == 'ADMIN' else 'dashboard'
    context = {
        'log': log,
        'visitor': visitor,
        'pre_reg': pre_reg,
        'host_user': host_user,
        'gates': gates,
        'next_target': next_target,
        'current_gate_id': get_guard_gate_id(),
        'current_guard_id': get_current_guard_id(),
    }
    if request.args.get('partial') == '1' or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return render_template('guard/_visitor_detail_body.html', **context)
    return render_template('guard/visitor_detail.html', **context)
