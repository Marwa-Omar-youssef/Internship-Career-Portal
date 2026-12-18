from flask import Blueprint,render_template,session,abort
from src.models.job_listing import JobListing
from src.models.skill_gap import SkillGap
from src.models.student import Student
bp=Blueprint('skill_gap',__name__)
@bp.route('/opportunities/<int:listing_id>/skill-gap')
def analyze(listing_id):
    listing=JobListing.get(listing_id)
    if not listing or listing['status']!='Published': abort(404)
    student=Student.by_user(session['user_id'])
    gap=SkillGap.compare(JobListing.skills(listing_id),Student.skills(student['student_id']))
    return render_template('student/skill_gap.html',listing=listing,**gap)
