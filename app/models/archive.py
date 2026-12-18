from datetime import datetime
from app import db

class VisitorArchive(db.Model):
    __tablename__ = 'visitor_archive'
    
    id = db.Column(db.Integer, primary_key=True)
    original_access_id = db.Column(db.Integer, nullable=False)
    access_id_code = db.Column(db.String(30), nullable=False)
    person_type = db.Column(db.String(20), nullable=False)
    person_name = db.Column(db.String(120), nullable=False)
    contact_phone = db.Column(db.String(20), nullable=True)
    college_id_or_emp_id = db.Column(db.String(30), nullable=True)
    host_name = db.Column(db.String(120), nullable=True)
    entry_gate_name = db.Column(db.String(100), nullable=False)
    exit_gate_name = db.Column(db.String(100), nullable=True)
    entry_time = db.Column(db.DateTime, nullable=False)
    exit_time = db.Column(db.DateTime, nullable=False)
    duration_minutes = db.Column(db.Integer, nullable=True)
    verification_method = db.Column(db.String(30), nullable=False)
    archived_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<VisitorArchive {self.access_id_code} - {self.person_name}>'
