from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from src.models.user import User

bp = Blueprint('auth', __name__)


@bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        user_id, errors = User.register(
            request.form.get('name', ''),
            request.form.get('email', ''),
            request.form.get('password', ''),
            request.form.get('role', ''),
            request.form.get('company_name', ''))
        if errors:
            for error in errors:
                flash(error, 'error')
        else:
            flash('Account created. Please log in.', 'success')
            return redirect(url_for('auth.login'))
    return render_template('auth/register.html')


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # A failed login must not leave an older account authenticated.
        session.clear()
        user = User.authenticate(request.form.get('email', ''), request.form.get('password', ''))
        if user is None:
            flash('Email or password is incorrect.', 'error')
        else:
            session.clear()
            session['user_id'] = user['user_id']
            session['role'] = user['role']
            session['name'] = user['name']
            return redirect(url_for('student.dashboard' if user['role'] == 'Student' else 'recruiter.dashboard'))
    return render_template('auth/login.html')


@bp.route('/logout', methods=['POST'])
def logout():
    session.clear()
    flash('You have logged out.', 'success')
    return redirect(url_for('auth.login'))
