from flask import Blueprint, jsonify, request
from flask_login import login_required
from app.models import AccessLog
from app.services import check_blacklist, find_member_by_id

api_bp = Blueprint('api', __name__, url_prefix='/api')

@api_bp.route('/lookup-member/<college_id>')
@login_required
def lookup_member(college_id):
    member, member_type = find_member_by_id(college_id)
    if not member:
        return jsonify({'found': False, 'message': 'ID not found'}), 404

    is_student = member_type == 'STUDENT'
    is_active_user = bool(member.user and member.user.is_active and member.user.approval_status == 'APPROVED')
    return jsonify({
        'found': True,
        'type': member_type,
        'id': member.id,
        'college_id': member.college_id_number if is_student else member.employee_id,
        'name': member.full_name,
        'department': member.department.name if member.department else '',
        'degree': member.degree_program if is_student else member.designation,
        'hostel': (member.hostel.name if member.hostel else 'Day Scholar') if is_student else (member.office_location or 'Faculty Office'),
        'room': (member.room_number or 'N/A') if is_student else 'N/A',
        'photo_url': member.photo_url,
        'is_inside': member.is_inside_campus,
        'is_active': is_active_user,
        'approval_status': member.user.approval_status if member.user else None
    })

@api_bp.route('/check-blacklist')
@login_required
def api_check_blacklist():
    phone = request.args.get('phone')
    govt_id = request.args.get('govt_id')
    name = request.args.get('name')
    
    match = check_blacklist(phone=phone, govt_id=govt_id, name=name)
    if match:
        return jsonify({
            'blacklisted': True,
            'name': match.name,
            'reason': match.reason
        })
    return jsonify({'blacklisted': False})

@api_bp.route('/live-stats')
@login_required
def live_stats():
    inside_count = AccessLog.query.filter_by(status='INSIDE').count()
    return jsonify({'active_inside': inside_count})
