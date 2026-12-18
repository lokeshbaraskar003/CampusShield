from app.routes.auth import auth_bp
from app.routes.admin import admin_bp
from app.routes.guard import guard_bp
from app.routes.student import student_bp
from app.routes.faculty import faculty_bp
from app.routes.reports import reports_bp
from app.routes.api import api_bp

__all__ = [
    'auth_bp',
    'admin_bp',
    'guard_bp',
    'student_bp',
    'faculty_bp',
    'reports_bp',
    'api_bp'
]
