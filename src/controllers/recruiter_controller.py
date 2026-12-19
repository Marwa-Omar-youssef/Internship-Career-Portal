from flask import Blueprint,render_template,session,flash,redirect,url_for
from src.models.recruiter import Recruiter
from src.models.job_listing import JobListing
bp=Blueprint('recruiter',__name__)
@bp.route('/recruiter')
def dashboard():
    recruiter=Recruiter.by_user(session['user_id'])
    if recruiter is None:
        flash('Complete your company profile before managing listings.', 'error')
        return redirect(url_for('profile.recruiter_profile'))
    listings=JobListing.owned_all(recruiter['recruiter_id'])
    return render_template('recruiter/dashboard.html',recruiter=recruiter,listings=listings)
