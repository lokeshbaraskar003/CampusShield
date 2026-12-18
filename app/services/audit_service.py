from flask import request
from flask_login import current_user
from app import db
from app.models import AuditLog

def log_audit(action, details=None, user_id=None):
    try:
        actual_user_id = user_id or (current_user.id if current_user and current_user.is_authenticated else None)
        ip_addr = request.remote_addr if request else '127.0.0.1'
        
        audit_entry = AuditLog(
            user_id=actual_user_id,
            action=action,
            ip_address=ip_addr,
            details=details
        )
        db.session.add(audit_entry)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        print(f"Audit log failed: {str(e)}")
