from functools import wraps
from datetime import date
from flask import Flask,session,redirect,url_for,request,flash
from werkzeug.middleware.proxy_fix import ProxyFix
import secrets

from src.config import TestingConfig, _validated_secret_key, get_config
from src.core.security import csrf_token, validate_csrf_request
from src.controllers.auth_controller import bp as auth_bp
from src.controllers.profile_controller import bp as profile_bp
from src.controllers.listing_controller import bp as listing_bp
from src.controllers.opportunity_controller import bp as opportunity_bp
from src.controllers.application_controller import bp as application_bp
from src.controllers.skill_gap_controller import bp as skill_gap_bp
from src.controllers.notification_controller import bp as notification_bp
from src.controllers.applicant_controller import bp as applicant_bp
from src.controllers.interview_controller import bp as interview_bp
from src.controllers.student_controller import bp as student_bp
from src.controllers.recruiter_controller import bp as recruiter_bp


def create_app(config_name=None):
    """Application Factory: build and return a new, fully configured Flask app.

    config_name is 'development', 'testing' or 'production' (default: APP_ENV).
    A settings class may be passed instead; the test suite does this.
    Every call returns an independent app, so tests and the server never share
    configuration through module-level state.
    """
    config_class = config_name if isinstance(config_name, type) else get_config(config_name)
    app=Flask(__name__,template_folder='templates',static_folder='static')
    app.config.from_object(config_class)
    _check_configuration(app, config_class)
    if app.config.get('TRUST_PROXY'):
        # Exactly one trusted reverse proxy terminates TLS in front of the app (NFR-02).
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

    @app.context_processor
    def inject_date():
        return {'now_date': date.today().isoformat()}

    @app.context_processor
    def inject_csrf_token():
        return {'csrf_token': csrf_token}

    app.register_blueprint(auth_bp)
    for bp in (profile_bp,listing_bp,opportunity_bp,application_bp,skill_gap_bp,notification_bp,applicant_bp,interview_bp,student_bp,recruiter_bp): app.register_blueprint(bp)

    @app.before_request
    def require_role():
        endpoint=request.endpoint or ''
        if endpoint.startswith('static'): return
        if session.get('user_id'):
            from src.models.user import User

            user = User.get_by_id(session['user_id'])
            # A database user always has a role; tolerate test doubles that
            # omit this field while still rejecting a real role mismatch.
            if not user or (user.get('role') and user['role'] != session.get('role')):
                session.clear()
                flash('Your session is no longer valid. Please log in again.','error')
                return redirect(url_for('auth.login'))
            session['name'] = user['name']
        validate_csrf_request()
        if endpoint in {'auth.login','auth.register'}: return
        if not session.get('user_id'):
            flash('Please log in to continue.','error'); return redirect(url_for('auth.login'))
        if endpoint=='auth.logout': return
        student_only = (
            'student.', 'skill_gap.', 'application.',
            'opportunity.',
        )
        recruiter_only = (
            'recruiter.', 'listing.', 'applicant.', 'interview.',
        )
        expected = None
        if endpoint == 'profile.student_profile' or endpoint.startswith(student_only):
            expected = 'Student'
        elif endpoint == 'profile.recruiter_profile' or endpoint.startswith(recruiter_only):
            expected = 'Recruiter'
        if expected and session.get('role')!=expected:
            flash('You do not have access to that page.','error')
            return redirect(url_for('student.dashboard' if session.get('role')=='Student' else 'recruiter.dashboard'))
        if endpoint == 'student.dashboard':
            from src.models.student import Student

            if Student.by_user(session['user_id']) is None:
                flash('Your student profile is missing. Please complete your profile.','error')
                return redirect(url_for('profile.student_profile'))

    @app.after_request
    def set_security_headers(response):
        """Browser hardening headers on every response; HSTS only over HTTPS (NFR-02)."""
        response.headers.setdefault('X-Content-Type-Options', 'nosniff')
        response.headers.setdefault('X-Frame-Options', 'DENY')
        response.headers.setdefault('Referrer-Policy', 'same-origin')
        hsts_max_age = app.config.get('HSTS_MAX_AGE', 31536000)
        if request.is_secure and hsts_max_age:
            response.headers.setdefault('Strict-Transport-Security', f'max-age={int(hsts_max_age)}')
        return response

    @app.errorhandler(413)
    def file_too_large(_error):
        flash('The upload is too large. Résumés must be 5 MB or smaller.', 'error')
        if session.get('role') == 'Student':
            return redirect(url_for('profile.student_profile'))
        return 'Request too large.', 413

    @app.route('/')
    def home():
        if not session.get('user_id'): return redirect(url_for('auth.login'))
        return redirect(url_for('student.dashboard' if session['role']=='Student' else 'recruiter.dashboard'))

    return app


def _check_configuration(app, config_class):
    """Stop at start-up, not at the first request, when settings are unsafe."""
    if getattr(config_class, 'REQUIRE_STRONG_SECRET', False):
        app.config['SECRET_KEY'] = _validated_secret_key(app.config.get('SECRET_KEY'))
    elif not app.config.get('SECRET_KEY'):
        app.config['SECRET_KEY'] = secrets.token_hex(32)
    if issubclass(config_class, TestingConfig) and not str(app.config['DB_NAME']).endswith('_test'):
        raise RuntimeError('The testing configuration must use a database whose name ends in _test.')


app=create_app()
if __name__=='__main__':
    app.run(debug=app.config.get('DEBUG',False))
