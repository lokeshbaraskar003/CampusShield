from datetime import datetime
from app import db

class AccessLog(db.Model):
    __tablename__ = 'access_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    access_id_code = db.Column(db.String(30), unique=True, nullable=False, index=True) # LOG-849201
    person_type = db.Column(db.String(20), nullable=False) # STUDENT, FACULTY, VISITOR, DELIVERY, WORKER
    
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=True)
    faculty_id = db.Column(db.Integer, db.ForeignKey('faculty.id'), nullable=True)
    visitor_id = db.Column(db.Integer, db.ForeignKey('visitors.id'), nullable=True)
    pre_registration_id = db.Column(db.Integer, db.ForeignKey('pre_registrations.id'), nullable=True)
    host_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    
    gate_id = db.Column(db.Integer, db.ForeignKey('gates.id'), nullable=False)
    exit_gate_id = db.Column(db.Integer, db.ForeignKey('gates.id'), nullable=True)
    guard_id = db.Column(db.Integer, db.ForeignKey('security_guards.id'), nullable=True)
    exit_guard_id = db.Column(db.Integer, db.ForeignKey('security_guards.id'), nullable=True)
    
    entry_time = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    exit_time = db.Column(db.DateTime, nullable=True, index=True)
    duration_minutes = db.Column(db.Integer, nullable=True)
    
    status = db.Column(db.String(20), default='INSIDE', nullable=False, index=True) # INSIDE, EXITED, DENIED, BLACKLISTED
    verification_method = db.Column(db.String(30), nullable=False, default='MANUAL_GUARD') # COLLEGE_ID_LOOKUP, PRE_REG_CODE, MANUAL_GUARD, QR_SCAN
    notes = db.Column(db.Text, nullable=True)
    
    # Relationships for gates & guards
    entry_gate = db.relationship('Gate', foreign_keys=[gate_id])
    exit_gate = db.relationship('Gate', foreign_keys=[exit_gate_id])
    entry_guard = db.relationship('SecurityGuard', foreign_keys=[guard_id])
    exit_guard = db.relationship('SecurityGuard', foreign_keys=[exit_guard_id])
    student = db.relationship('Student', foreign_keys=[student_id])
    faculty = db.relationship('Faculty', foreign_keys=[faculty_id])
    host_user = db.relationship('User', foreign_keys=[host_user_id])

    @property
    def is_pre_registered(self):
        return bool(self.pre_registration_id)

    @property
    def resolved_host_user(self):
        """Returns the linked host User directly or from the associated PreRegistration."""
        if self.host_user:
            return self.host_user
        if self.pre_registration_id:
            from app.models.visitor import PreRegistration
            pre = db.session.get(PreRegistration, self.pre_registration_id)
            if pre:
                return pre.host_user
        return None

    @property
    def host_display(self):
        """Returns host name, college/employee ID, and role label if a host user is linked."""
        target_host = self.resolved_host_user
        if not target_host:
            return None
        if target_host.student_profile:
            return {
                'name': target_host.student_profile.full_name,
                'id': target_host.student_profile.college_id_number,
                'role': 'Student'
            }
        if target_host.faculty_profile:
            return {
                'name': target_host.faculty_profile.full_name,
                'id': target_host.faculty_profile.employee_id,
                'role': 'Faculty'
            }
        return {
            'name': target_host.username,
            'id': target_host.username,
            'role': target_host.role_name or 'Member'
        }

    @property
    def person_display_name(self):
        if self.person_type == 'STUDENT' and self.student:
            return f"{self.student.full_name} ({self.student.college_id_number})"
        elif self.person_type == 'FACULTY' and self.faculty:
            return f"{self.faculty.full_name} ({self.faculty.employee_id})"
        elif self.visitor:
            return f"{self.visitor.full_name} ({self.visitor.phone})"
        return 'Unknown'

    def calculate_duration(self):
        if self.entry_time and self.exit_time:
            delta = self.exit_time - self.entry_time
            self.duration_minutes = int(delta.total_seconds() / 60)
            return self.duration_minutes
        return None

    def __repr__(self):
        return f'<AccessLog {self.access_id_code} - {self.person_type} - {self.status}>'

class BlacklistedVisitor(db.Model):
    __tablename__ = 'blacklisted_visitors'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=True, index=True)
    govt_id_number = db.Column(db.String(50), nullable=True, index=True)
    reason = db.Column(db.Text, nullable=False)
    added_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='ACTIVE') # ACTIVE, INACTIVE

    added_by = db.relationship('User', foreign_keys=[added_by_user_id])

class Notification(db.Model):
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    recipient_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    message = db.Column(db.Text, nullable=False)
    type = db.Column(db.String(30), default='INFO') # INFO, ARRIVAL, SECURITY, PRE_REG
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class AuditLog(db.Model):
    __tablename__ = 'audit_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    action = db.Column(db.String(80), nullable=False) # LOGIN, MEMBER_VERIFY, VISITOR_REG, ENTRY, EXIT, BLACKLIST_ADD, SETTINGS_CHANGE
    ip_address = db.Column(db.String(50), nullable=True)
    details = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)

class SystemSetting(db.Model):
    __tablename__ = 'system_settings'
    
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(50), unique=True, nullable=False)
    value = db.Column(db.String(255), nullable=False)
    description = db.Column(db.String(200))
