import os
import shutil
import socket
import subprocess
import threading
from sqlalchemy import text
from werkzeug.serving import make_server
from app import create_app, db
from app.models import User, Role, Department, Hostel, Gate, Student, Faculty, SecurityGuard, AccessLog


def ensure_sqlite_schema_updates():
    """Adds new columns safely when upgrading an existing SQLite database."""
    engine_url = str(db.engine.url)
    if not engine_url.startswith('sqlite'):
        return
    visitor_cols = {row[1] for row in db.session.execute(text("PRAGMA table_info(visitors)")).fetchall()}
    if 'vehicle_photo_url' not in visitor_cols:
        db.session.execute(text("ALTER TABLE visitors ADD COLUMN vehicle_photo_url VARCHAR(255)"))
    if 'extra_photos' not in visitor_cols:
        db.session.execute(text("ALTER TABLE visitors ADD COLUMN extra_photos TEXT"))

    user_cols = {row[1] for row in db.session.execute(text("PRAGMA table_info(users)")).fetchall()}
    if 'email_verified' not in user_cols:
        db.session.execute(text("ALTER TABLE users ADD COLUMN email_verified BOOLEAN NOT NULL DEFAULT 1"))
    db.session.commit()


def ensure_uoh_two_gates():
    """Ensures UoH has strictly two 24x7 gates: South Gate and North Gate."""
    south = Gate.query.filter(Gate.name.ilike('%south%')).first()
    north = Gate.query.filter(Gate.name.ilike('%north%')).first()

    if not south:
        south = Gate(gate_number='South Gate', name='South Gate', location_description='South Campus Entrance — Open 24x7', is_active=True)
        db.session.add(south)
    else:
        south.gate_number = 'South Gate'
        south.name = 'South Gate'
        south.location_description = 'South Campus Entrance — Open 24x7'
        south.is_active = True

    if not north:
        main_legacy = Gate.query.filter(Gate.name.ilike('%main%')).first()
        if main_legacy and main_legacy.id != south.id:
            north = main_legacy
        else:
            north = Gate(gate_number='North Gate', name='North Gate', location_description='North Campus Entrance — Open 24x7', is_active=True)
            db.session.add(north)

    north.gate_number = 'North Gate'
    north.name = 'North Gate'
    north.location_description = 'North Campus Entrance — Open 24x7'
    north.is_active = True
    db.session.flush()

    keep_ids = {south.id, north.id}
    extra_gates = Gate.query.filter(~Gate.id.in_(keep_ids)).all()
    for extra in extra_gates:
        AccessLog.query.filter_by(gate_id=extra.id).update({'gate_id': north.id})
        AccessLog.query.filter_by(exit_gate_id=extra.id).update({'exit_gate_id': north.id})
        SecurityGuard.query.filter_by(assigned_gate_id=extra.id).update({'assigned_gate_id': north.id})
        db.session.delete(extra)

    db.session.commit()


def _detect_local_ips():
    ips = {'127.0.0.1'}
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ips.add(info[4][0])
    except Exception:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(('8.8.8.8', 80))
            ips.add(s.getsockname()[0])
    except Exception:
        pass
    return sorted(ips)


def ensure_local_ssl_cert():
    """Generates a self-signed TLS cert in instance/ssl/ for LAN HTTPS webcam support."""
    ssl_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance', 'ssl')
    cert_path = os.path.join(ssl_dir, 'cert.pem')
    key_path = os.path.join(ssl_dir, 'key.pem')
    if os.path.exists(cert_path) and os.path.exists(key_path):
        return cert_path, key_path

    openssl_bin = shutil.which('openssl')
    if not openssl_bin:
        git_openssl = r'C:\Program Files\Git\usr\bin\openssl.exe'
        if os.path.exists(git_openssl):
            openssl_bin = git_openssl
    if not openssl_bin:
        return None, None

    os.makedirs(ssl_dir, exist_ok=True)
    san_entries = ['DNS:localhost'] + [f'IP:{ip}' for ip in _detect_local_ips()]
    san_value = ','.join(san_entries)

    try:
        subprocess.run(
            [
                openssl_bin, 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                '-keyout', key_path,
                '-out', cert_path,
                '-days', '365',
                '-subj', '/CN=CampusShield-Local',
                '-addext', f'subjectAltName={san_value}',
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return cert_path, key_path
    except Exception as exc:
        print(f"Could not generate local HTTPS certificate: {exc}")
        return None, None


def start_https_mirror_server(flask_app, port=5443):
    """Starts an HTTPS mirror server alongside HTTP so LAN laptops can use live WebRTC cameras."""
    cert_path, key_path = ensure_local_ssl_cert()
    if not cert_path or not key_path:
        return

    try:
        https_srv = make_server('0.0.0.0', port, flask_app, ssl_context=(cert_path, key_path), threaded=True)
        flask_app.config['HTTPS_MIRROR_PORT'] = port
        thread = threading.Thread(target=https_srv.serve_forever, daemon=True)
        thread.start()
        for ip in _detect_local_ips():
            if ip != '127.0.0.1':
                print(f" * HTTPS LAN Camera URL: https://{ip}:{port}")
        print(f" * HTTPS Local Camera URL: https://127.0.0.1:{port}")
    except OSError as exc:
        print(f"Could not start HTTPS mirror on port {port}: {exc}")


app = create_app()


@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'User': User,
        'Role': Role,
        'Department': Department,
        'Hostel': Hostel,
        'Gate': Gate,
        'Student': Student,
        'Faculty': Faculty,
        'SecurityGuard': SecurityGuard,
        'AccessLog': AccessLog
    }


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        ensure_sqlite_schema_updates()
        # Auto-seed if database is empty
        if not User.query.first():
            from seed import seed_database
            print("Database empty. Auto-seeding initial data...")
            seed_database()
        ensure_uoh_two_gates()

    if os.environ.get('WERKZEUG_RUN_MAIN') == 'true':
        start_https_mirror_server(app, port=5443)

    app.run(host='0.0.0.0', port=5000, debug=True)
