from flask import Blueprint,render_template,session
from src.models.recruiter import Recruiter
from src.models.job_listing import JobListing
bp=Blueprint('recruiter',__name__)
@bp.route('/recruiter')
def dashboard():
    recruiter=Recruiter.by_user(session['user_id']); listings=JobListing.owned_all(recruiter['recruiter_id'])
    return render_template('recruiter/dashboard.html',recruiter=recruiter,listings=listings)
