from urllib.parse import urlsplit
from flask import Flask, render_template, request, redirect
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_mail import Mail

db = SQLAlchemy()
login_manager = LoginManager()
mail = Mail()

def create_app(config_class='config.Config'):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)
    mail.init_app(app)

    login_manager.login_view = 'auth.login'
    login_manager.login_message_category = 'warning'

    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    @app.before_request
    def redirect_lan_http_to_https():
        """Upgrade plain HTTP LAN requests to HTTPS mirror so browser camera permissions work."""
        https_port = app.config.get('HTTPS_MIRROR_PORT')
        if (
            not https_port
            or request.is_secure
            or request.method not in ('GET', 'HEAD')
            or request.path.startswith('/static/')
        ):
            return None

        hostname = (urlsplit(f"//{request.host}").hostname or '').lower()
        if hostname in ('', 'localhost', '127.0.0.1', '::1', 'testclient'):
            return None

        host_part = f"[{hostname}]" if ':' in hostname else hostname
        target_path = request.full_path if request.query_string else request.path
        return redirect(f"https://{host_part}:{https_port}{target_path}", code=302)

    # Register Blueprints
    from app.routes import (
        auth_bp, admin_bp, guard_bp, student_bp, faculty_bp, reports_bp, api_bp
    )
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(guard_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(faculty_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(api_bp)

    @app.errorhandler(404)
    def not_found_error(error):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return render_template('errors/500.html'), 500

    return app
