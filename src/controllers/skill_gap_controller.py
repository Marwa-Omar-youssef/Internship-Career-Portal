from flask import Blueprint,render_template,session,abort
from src.models.job_listing import JobListing
from src.models.student import Student
bp=Blueprint('skill_gap',__name__)
@bp.route('/opportunities/<int:listing_id>/skill-gap')
def analyze(listing_id):
    listing=JobListing.get(listing_id)
    if not listing or listing['status']!='Published': abort(404)
    student=Student.by_user(session['user_id']); required=JobListing.skills(listing_id); owned=Student.skills(student['student_id'])
    mine={s['skill_id'] for s in owned}; matching=[s for s in required if s['skill_id'] in mine]; missing=[s for s in required if s['skill_id'] not in mine]
    percent=round(len(matching)*100/len(required)) if required else None
    has_skills=bool(owned)
    return render_template('student/skill_gap.html',listing=listing,matching=matching,missing=missing,percent=percent,has_skills=has_skills)
