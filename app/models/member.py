from app import db

class Student(db.Model):
    __tablename__ = 'students'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False)
    college_id_number = db.Column(db.String(30), unique=True, nullable=False, index=True) # e.g. 25MCMC27
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'), nullable=False)
    degree_program = db.Column(db.String(50), nullable=False) # e.g., MCA, M.Tech, Ph.D.
    batch_year = db.Column(db.Integer, nullable=False)
    hostel_id = db.Column(db.Integer, db.ForeignKey('hostels.id'), nullable=True)
    room_number = db.Column(db.String(20), nullable=True)
    phone = db.Column(db.String(20), nullable=False, index=True)
    photo_url = db.Column(db.String(255), default='https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=400')
    id_card_proof_url = db.Column(db.String(255), nullable=True)
    is_inside_campus = db.Column(db.Boolean, default=True)

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def __repr__(self):
        return f'<Student {self.college_id_number} - {self.full_name}>'

class Faculty(db.Model):
    __tablename__ = 'faculty'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False)
    employee_id = db.Column(db.String(30), unique=True, nullable=False, index=True) # e.g. UOH-FAC-101
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'), nullable=False)
    designation = db.Column(db.String(80), nullable=False) # e.g., Assistant Professor, Professor
    office_location = db.Column(db.String(120), nullable=True)
    phone = db.Column(db.String(20), nullable=False)
    photo_url = db.Column(db.String(255), default='https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=400')
    id_card_proof_url = db.Column(db.String(255), nullable=True)
    is_inside_campus = db.Column(db.Boolean, default=True)

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def __repr__(self):
        return f'<Faculty {self.employee_id} - {self.full_name}>'

class SecurityGuard(db.Model):
    __tablename__ = 'security_guards'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False)
    badge_number = db.Column(db.String(30), unique=True, nullable=False)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    assigned_gate_id = db.Column(db.Integer, db.ForeignKey('gates.id'), nullable=True)
    phone = db.Column(db.String(20), nullable=False)
    photo_url = db.Column(db.String(255), default='https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=400')
    id_card_proof_url = db.Column(db.String(255), nullable=True)

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def __repr__(self):
        return f'<SecurityGuard {self.badge_number} - {self.full_name}>'
