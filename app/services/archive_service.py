from datetime import datetime, timedelta
from app import db
from app.models import AccessLog, VisitorArchive, SystemSetting
from app.services.audit_service import log_audit

def get_retention_period_days():
    setting = SystemSetting.query.filter_by(key='retention_period_days').first()
    if setting and setting.value.isdigit():
        return int(setting.value)
    return 30 # Default 30 days retention

def run_archival():
    """
    Migrates completed EXITED logs older than retention period into visitor_archive table.
    CRITICAL RULE: Active INSIDE occupants are NEVER archived regardless of age.
    """
    retention_days = get_retention_period_days()
    cutoff_date = datetime.utcnow() - timedelta(days=retention_days)
    
    # Query candidates: status must be EXITED and exit_time older than cutoff
    candidates = AccessLog.query.filter(
        AccessLog.status == 'EXITED',
        AccessLog.exit_time <= cutoff_date
    ).all()
    
    archived_count = 0
    for log in candidates:
        # STRICT SAFETY CHECK
        if log.status == 'INSIDE':
            continue
            
        # Determine person display details
        person_name = "Unknown"
        phone = None
        college_or_emp_id = None
        
        if log.person_type == 'STUDENT' and log.student:
            person_name = log.student.full_name
            phone = log.student.phone
            college_or_emp_id = log.student.college_id_number
        elif log.person_type == 'FACULTY' and log.faculty:
            person_name = log.faculty.full_name
            phone = log.faculty.phone
            college_or_emp_id = log.faculty.employee_id
        elif log.visitor:
            person_name = log.visitor.full_name
            phone = log.visitor.phone
            college_or_emp_id = log.visitor.govt_id_number
            
        host_name = log.host_user.username if log.host_user else None
        entry_gate_name = log.entry_gate.name if log.entry_gate else "Unknown Gate"
        exit_gate_name = log.exit_gate.name if log.exit_gate else "Unknown Gate"
        
        archive_entry = VisitorArchive(
            original_access_id=log.id,
            access_id_code=log.access_id_code,
            person_type=log.person_type,
            person_name=person_name,
            contact_phone=phone,
            college_id_or_emp_id=college_or_emp_id,
            host_name=host_name,
            entry_gate_name=entry_gate_name,
            exit_gate_name=exit_gate_name,
            entry_time=log.entry_time,
            exit_time=log.exit_time or datetime.utcnow(),
            duration_minutes=log.duration_minutes or 0,
            verification_method=log.verification_method
        )
        
        db.session.add(archive_entry)
        db.session.delete(log)
        archived_count += 1
        
    db.session.commit()
    log_audit("DATA_ARCHIVAL", f"Archival completed. Migrated {archived_count} historical records older than {retention_days} days into visitor_archive.")
    return archived_count
