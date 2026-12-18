import os
from dotenv import load_dotenv

basedir = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(basedir, '.env'))

class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'campusshield-super-secret-key-2026')
    
    # SQLite fallback for easy evaluation, PostgreSQL for production
    db_url = os.getenv('DATABASE_URL')
    if not db_url:
        db_path = os.path.join(basedir, 'instance', 'campusshield.db')
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        SQLALCHEMY_DATABASE_URI = f'sqlite:///{db_path}'
    elif db_url == 'sqlite:///:memory:':
        SQLALCHEMY_DATABASE_URI = db_url
    elif db_url.startswith('sqlite:///'):
        SQLALCHEMY_DATABASE_URI = db_url
    elif db_url.startswith('sqlite'):
        db_path = os.path.join(basedir, 'instance', 'campusshield.db')
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        SQLALCHEMY_DATABASE_URI = f'sqlite:///{db_path}'
    else:
        SQLALCHEMY_DATABASE_URI = db_url

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Flask-Mail configuration
    MAIL_SERVER = os.getenv('MAIL_SERVER', 'localhost')
    MAIL_PORT = int(os.getenv('MAIL_PORT', 25))
    MAIL_USE_TLS = os.getenv('MAIL_USE_TLS', 'False').lower() in ['true', 'on', '1']
    MAIL_USE_SSL = os.getenv('MAIL_USE_SSL', 'False').lower() in ['true', 'on', '1']
    MAIL_USERNAME = os.getenv('MAIL_USERNAME')
    MAIL_PASSWORD = (os.getenv('MAIL_PASSWORD') or '').replace(' ', '') or None
    MAIL_DEFAULT_SENDER = os.getenv('MAIL_DEFAULT_SENDER') or MAIL_USERNAME or 'noreply@campusshield.uohyd.ac.in'
    # HTTPS Port-443 Email Relay (works on University Wi-Fi where SMTP ports 587/465 are blocked)
    MAIL_WEBHOOK_URL = (os.getenv('MAIL_WEBHOOK_URL') or '').strip()
    MAIL_WEBHOOK_SECRET = (os.getenv('MAIL_WEBHOOK_SECRET') or '').strip()
    BREVO_API_KEY = (os.getenv('BREVO_API_KEY') or '').strip()
    
    # Upload Folder Configuration
    UPLOAD_FOLDER = os.path.join(basedir, 'app', 'static', 'images', 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max upload
    SEND_FILE_MAX_AGE_DEFAULT = 0  # Ensure browsers always fetch latest JS/CSS updates
