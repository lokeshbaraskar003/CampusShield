import csv
from io import StringIO
from datetime import datetime
from flask import Blueprint, render_template, request, make_response, flash
from flask_login import login_required
from app import db
from app.models import AccessLog, Department, Hostel, Gate, VisitorCategory
from app.routes.admin import admin_required

reports_bp = Blueprint('reports', __name__, url_prefix='/reports')

@reports_bp.route('/')
@login_required
@admin_required
def index():
    person_type = request.args.get('person_type', '')
    gate_id = request.args.get('gate_id', '')
    status = request.args.get('status', '')
    export_csv = request.args.get('export', '') == 'csv'
    
    query = AccessLog.query
    if person_type:
        query = query.filter_by(person_type=person_type)
    if gate_id and gate_id.isdigit():
        query = query.filter_by(gate_id=int(gate_id))
    if status:
        query = query.filter_by(status=status)
        
    logs = query.order_by(AccessLog.entry_time.desc()).limit(500).all()
    
    if export_csv:
        si = StringIO()
        cw = csv.writer(si)
        cw.writerow(['Access Code', 'Person Type', 'Name', 'Entry Gate', 'Entry Time', 'Exit Gate', 'Exit Time', 'Duration (mins)', 'Status', 'Method'])
        
        for log in logs:
            cw.writerow([
                log.access_id_code,
                log.person_type,
                log.person_display_name,
                log.entry_gate.name if log.entry_gate else '',
                log.entry_time.strftime('%Y-%m-%d %H:%M:%S') if log.entry_time else '',
                log.exit_gate.name if log.exit_gate else '',
                log.exit_time.strftime('%Y-%m-%d %H:%M:%S') if log.exit_time else '',
                log.duration_minutes or 0,
                log.status,
                log.verification_method
            ])
            
        output = make_response(si.getvalue())
        output.headers["Content-Disposition"] = "attachment; filename=CampusShield_Report.csv"
        output.headers["Content-type"] = "text/csv"
        return output
        
    gates = Gate.query.all()
    return render_template('reports/index.html', logs=logs, gates=gates, person_type=person_type, selected_gate=gate_id, selected_status=status)
