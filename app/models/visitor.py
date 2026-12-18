import io
import json
import base64
from datetime import datetime
from app import db

class VisitorCategory(db.Model):
    __tablename__ = 'visitor_categories'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False) # Parent/Guardian, Guest, Official, Vendor, Service Provider, Delivery, Temp Worker, Other
    type_group = db.Column(db.String(20), nullable=False) # VISITOR, DELIVERY, WORKER
    description = db.Column(db.String(150))
    
    pre_registrations = db.relationship('PreRegistration', backref='category', lazy='dynamic')

class Visitor(db.Model):
    __tablename__ = 'visitors'
    
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False, index=True)
    address = db.Column(db.Text, nullable=True)
    govt_id_type = db.Column(db.String(30), nullable=True) # Aadhaar Card, PAN Card, Driving License, Voter ID
    govt_id_number = db.Column(db.String(50), nullable=True, index=True)
    photo_url = db.Column(db.String(255), nullable=True)
    vehicle_number = db.Column(db.String(30), nullable=True)
    vehicle_photo_url = db.Column(db.String(255), nullable=True)
    extra_photos = db.Column(db.Text, nullable=True)  # JSON array of additional image URLs
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    access_logs = db.relationship('AccessLog', backref='visitor', lazy='dynamic')

    @property
    def extra_photo_list(self):
        """Returns a safe Python list of additional photo URLs."""
        if not self.extra_photos:
            return []
        try:
            data = json.loads(self.extra_photos)
            return data if isinstance(data, list) else []
        except (ValueError, TypeError):
            return []

    def __repr__(self):
        return f'<Visitor {self.full_name} ({self.phone})>'

class PreRegistration(db.Model):
    __tablename__ = 'pre_registrations'
    
    id = db.Column(db.Integer, primary_key=True)
    reference_code = db.Column(db.String(30), unique=True, nullable=False, index=True) # e.g. PR-849201
    created_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    visitor_name = db.Column(db.String(100), nullable=False)
    visitor_phone = db.Column(db.String(20), nullable=False)
    govt_id_type = db.Column(db.String(30), nullable=True)
    govt_id_number = db.Column(db.String(50), nullable=True)
    vehicle_number = db.Column(db.String(30), nullable=True)
    photo_url = db.Column(db.String(255), nullable=True)
    category_id = db.Column(db.Integer, db.ForeignKey('visitor_categories.id'), nullable=False)
    relationship = db.Column(db.String(50), nullable=True)
    purpose = db.Column(db.Text, nullable=False)
    visit_date = db.Column(db.Date, nullable=False)
    expected_arrival = db.Column(db.Time, nullable=True)
    expected_departure = db.Column(db.Time, nullable=True)
    destination_info = db.Column(db.String(120), nullable=True) # Hostel Name, Department Name, Room No
    status = db.Column(db.String(25), default='PRE_REGISTERED') # PRE_REGISTERED, VERIFIED, INSIDE, EXITED, REJECTED, EXPIRED, CANCELLED
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    access_logs = db.relationship('AccessLog', backref='pre_registration', lazy='dynamic')

    def get_qr_base64(self):
        """Generates a base64 encoded PNG QR code Data URL for this pre-registration."""
        try:
            import qrcode
            qr_data = f"CAMPUSSHIELD:QR:{self.reference_code}"
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_M,
                box_size=6,
                border=2,
            )
            qr.add_data(qr_data)
            qr.make(fit=True)
            img = qr.make_image(fill_color="#000000", back_color="#ffffff")
            
            buf = io.BytesIO()
            img.save(buf, format='PNG')
            buf.seek(0)
            img_base64 = base64.b64encode(buf.getvalue()).decode('utf-8')
            return f"data:image/png;base64,{img_base64}"
        except Exception as e:
            # Fallback to Google Charts QR API or placeholder if qrcode module fails
            return f"https://api.qrserver.com/v1/create-qr-code/?size=180x180&data=CAMPUSSHIELD:QR:{self.reference_code}"

    def __repr__(self):
        return f'<PreRegistration {self.reference_code} - {self.visitor_name}>'
