from pathlib import Path

from flask import (Blueprint, abort, current_app, flash, redirect, render_template,
                   request, send_file, session, url_for)

from src.config import BASE_DIR
from src.core.db_singleton import Database
from src.models.recruiter import Recruiter
from src.models.resume import Resume
from src.models.skill import Skill
from src.models.student import Student
from src.models.user import DuplicateEmailError, User

bp = Blueprint('profile', __name__)


def _personal_profile_fields():
    """Read and normalize personal account fields shared by both profile forms."""
    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip().lower()
    errors = User.validate_profile(name, email)
    existing = User.get_by_email(email) if email and not errors else None
    if existing and existing['user_id'] != session['user_id']:
        errors.append('That email address is already registered.')
    return name, email, errors


@bp.route('/student/profile', methods=['GET', 'POST'])
def student_profile():
    user = User.get_by_id(session['user_id'])
    student = Student.by_user(session['user_id'])
    if student is None:
        Student.create(session['user_id'])
        student = Student.by_user(session['user_id'])
    skills = Skill.all()

    if request.method == 'POST':
        name, email, errors = _personal_profile_fields()
        university = request.form.get('university', '').strip()
        major = request.form.get('major', '').strip()
        year_text = request.form.get('graduation_year', '').strip()
        career_interests = request.form.get('career_interests', '').strip()

        if len(university) > 100:
            errors.append('University must be at most 100 characters.')
        if len(major) > 100:
            errors.append('Major must be at most 100 characters.')
        graduation_year = None
        if year_text:
            try:
                graduation_year = int(year_text)
                if not 1901 <= graduation_year <= 2155:
                    errors.append('Enter a valid graduation year.')
            except ValueError:
                errors.append('Graduation year must be a whole number.')

        try:
            requested_skill_ids = {int(value) for value in request.form.getlist('skill_ids')}
        except ValueError:
            requested_skill_ids = set()
            errors.append('Choose valid skills from the list.')
        valid_skill_ids = {skill['skill_id'] for skill in skills}
        if not requested_skill_ids.issubset(valid_skill_ids):
            errors.append('Choose valid skills from the list.')

        if errors:
            for error in errors:
                flash(error, 'error')
        else:
            try:
                with Database.transaction() as cursor:
                    User.update_profile(session['user_id'], name, email, cursor)
                    Student.update(
                        student['student_id'],
                        {
                            'university': university,
                            'major': major,
                            'graduation_year': graduation_year,
                            'career_interests': career_interests,
                        },
                        sorted(requested_skill_ids),
                        cursor,
                    )
            except DuplicateEmailError:
                flash('That email address is already registered.', 'error')
            else:
                session['name'] = name
                _save_resume_upload(student['student_id'])
                flash('Profile saved.', 'success')
                return redirect(url_for('profile.student_profile'))

    student['skills'] = Student.skills(student['student_id'])
    student['resumes'] = Student.resumes(student['student_id'])
    return render_template('student/profile.html', user=user, student=student, skills=skills)


def _save_resume_upload(student_id):
    """Validate and store an optional PDF résumé; the model records its path."""
    upload = request.files.get('resume')
    if not upload or not upload.filename:
        return
    ok, error = Resume.check_upload(upload)
    if not ok:
        flash(error, 'error')
        return
    _store_resume(student_id, upload)


def _store_resume(student_id, upload):
    """Save a validated résumé file and its row; remove the file if the row fails."""
    stored_path = None
    try:
        original, stored_path = Resume.store(upload, current_app.config['UPLOAD_FOLDER'])
        Student.add_resume(student_id, original, stored_path)
    except Exception:
        if stored_path:
            Path(stored_path).unlink(missing_ok=True)
        flash('The résumé could not be saved. Please try again.', 'error')
        return False
    return True


def _resolve_resume_file(stored_path):
    """Resolve legacy project-relative and absolute paths within upload storage."""
    upload_root = Path(current_app.config['UPLOAD_FOLDER']).expanduser()
    if not upload_root.is_absolute():
        upload_root = BASE_DIR / upload_root
    upload_root = upload_root.resolve()

    path = Path(stored_path).expanduser()
    candidates = [path] if path.is_absolute() else [BASE_DIR / path, upload_root / path]
    for candidate in candidates:
        try:
            resolved = candidate.resolve(strict=True)
            resolved.relative_to(upload_root)
        except (OSError, ValueError):
            continue
        if resolved.is_file():
            return resolved
    abort(404)


@bp.route('/recruiter/profile', methods=['GET', 'POST'])
def recruiter_profile():
    user = User.get_by_id(session['user_id'])
    if not user:
        session.clear()
        flash('Your session is no longer valid. Please log in again.', 'error')
        return redirect(url_for('auth.login'))
    recruiter = Recruiter.by_user(session['user_id'])

    if request.method == 'POST':
        name, email, errors = _personal_profile_fields()
        data = {key: request.form.get(key, '').strip() for key in
                ('company_name', 'industry', 'description', 'contact_information')}
        if not data['company_name']:
            errors.append('Company name is required.')
        if len(data['company_name']) > 150:
            errors.append('Company name must be at most 150 characters.')
        if len(data['industry']) > 100:
            errors.append('Industry must be at most 100 characters.')
        if len(data['contact_information']) > 255:
            errors.append('Contact information must be at most 255 characters.')

        if errors:
            for error in errors:
                flash(error, 'error')
        else:
            try:
                with Database.transaction() as cursor:
                    User.update_profile(session['user_id'], name, email, cursor)
                    if recruiter is None:
                        Recruiter.create(session['user_id'], data['company_name'], cursor)
                    else:
                        Recruiter.update(recruiter['recruiter_id'], data, cursor)
            except DuplicateEmailError:
                flash('That email address is already registered.', 'error')
            else:
                session['name'] = name
                flash('Company profile saved.', 'success')
                return redirect(url_for('profile.recruiter_profile'))

    return render_template('recruiter/profile.html', user=user, recruiter=recruiter)


@bp.route('/resume/<int:resume_id>')
def download_resume(resume_id):
    if session.get('role') == 'Student':
        student = Student.by_user(session['user_id'])
        if not student:
            abort(404)
        resume = Resume.by_id(resume_id)
        if not resume or resume['student_id'] != student['student_id']:
            abort(404)
    else:
        recruiter = Recruiter.by_user(session['user_id'])
        if not recruiter:
            abort(404)
        resume = Resume.for_recruiter(resume_id, recruiter['recruiter_id'])
        if not resume:
            abort(404)
    resume_path = _resolve_resume_file(resume['file_path'])
    return send_file(
        resume_path,
        mimetype='application/pdf',
        as_attachment=False,
        download_name=resume['file_name'],
    )
