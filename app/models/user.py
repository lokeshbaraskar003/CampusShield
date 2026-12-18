from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app import db

class Role(db.Model):
    __tablename__ = 'roles'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(30), unique=True, nullable=False)  # ADMIN, GUARD, STUDENT, FACULTY
    description = db.Column(db.String(150))
    
    users = db.relationship('User', backref='role', lazy='dynamic')

    def __repr__(self):
        return f'<Role {self.name}>'

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False, index=True) # College ID or employee ID or admin name
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    email_verified = db.Column(db.Boolean, default=True, nullable=False)
    approval_status = db.Column(db.String(20), default='APPROVED') # EMAIL_UNVERIFIED, PENDING, APPROVED, REJECTED
    rejection_reason = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    # Relationships
    student_profile = db.relationship('Student', backref='user', uselist=False, cascade="all, delete-orphan")
    faculty_profile = db.relationship('Faculty', backref='user', uselist=False, cascade="all, delete-orphan")
    guard_profile = db.relationship('SecurityGuard', backref='user', uselist=False, cascade="all, delete-orphan")
    
    pre_registrations = db.relationship('PreRegistration', backref='host_user', lazy='dynamic', foreign_keys='PreRegistration.created_by_user_id')
    notifications = db.relationship('Notification', backref='recipient', lazy='dynamic')
    audit_logs = db.relationship('AuditLog', backref='performer', lazy='dynamic')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
        
    @property
    def role_name(self):
        return self.role.name if self.role else ''

    def __repr__(self):
        return f'<User {self.username} ({self.role_name})>'

class Department(db.Model):
    __tablename__ = 'departments'
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)  # e.g., SCIS, PHYS, CHEM
    name = db.Column(db.String(120), nullable=False)             # School of Computer and Information Sciences
    building_location = db.Column(db.String(120))
    
    students = db.relationship('Student', backref='department', lazy='dynamic')
    faculty_members = db.relationship('Faculty', backref='department', lazy='dynamic')

class Hostel(db.Model):
    __tablename__ = 'hostels'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)  # e.g., MHK Hostel, LH-1
    capacity = db.Column(db.Integer)
    warden_contact = db.Column(db.String(50))
    
    students = db.relationship('Student', backref='hostel', lazy='dynamic')

class Gate(db.Model):
    __tablename__ = 'gates'
    
    id = db.Column(db.Integer, primary_key=True)
    gate_number = db.Column(db.String(20), unique=True, nullable=False) # Gate 1, South Gate, Main Gate
    name = db.Column(db.String(100), nullable=False)
    location_description = db.Column(db.String(200))
    is_active = db.Column(db.Boolean, default=True)
    
    assigned_guards = db.relationship('SecurityGuard', backref='assigned_gate', lazy='dynamic')


class EmailOTP(db.Model):
    __tablename__ = 'email_otps'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    email = db.Column(db.String(120), nullable=False, index=True)
    purpose = db.Column(db.String(30), nullable=False, index=True)  # REGISTRATION, PASSWORD_RESET
    otp_hash = db.Column(db.String(255), nullable=False)
    attempts = db.Column(db.Integer, default=0, nullable=False)
    max_attempts = db.Column(db.Integer, default=5, nullable=False)
    is_used = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)

    user = db.relationship('User', foreign_keys=[user_id])

    def __repr__(self):
        return f'<EmailOTP {self.purpose} user={self.user_id} used={self.is_used}>'

