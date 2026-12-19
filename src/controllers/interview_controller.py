from datetime import datetime
from flask import Blueprint,render_template,request,session,redirect,url_for,flash,abort
from src.models.recruiter import Recruiter
from src.models.application import Application
from src.models.interview import Interview
from src.core.business_rules import can_schedule_interview
bp=Blueprint('interview',__name__)
@bp.route('/recruiter/applications/<int:application_id>/interview',methods=['GET','POST'])
def form(application_id):
    recruiter=Recruiter.by_user(session['user_id'])
    if not recruiter:
        flash('Complete your company profile before scheduling interviews.','error')
        return redirect(url_for('profile.recruiter_profile'))
    item=Application.owned(application_id,recruiter['recruiter_id'])
    if not item: abort(404)
    if not can_schedule_interview(item['status']):
        flash('Only shortlisted applications can have an interview scheduled.','error')
        return redirect(url_for('applicant.review',application_id=application_id))
    existing=Interview.by_application(application_id)
    if request.method=='POST':
        try:
            try: when=datetime.strptime(request.form.get('date_time',''),'%Y-%m-%dT%H:%M')
            except ValueError: raise ValueError('Enter a valid interview date and time.') from None
            fmt=request.form.get('format','').strip(); place=request.form.get('location_or_link','').strip()
            if not fmt or len(fmt)>30 or not place or len(place)>255: raise ValueError('Enter interview format and location or meeting link.')
            Interview.save(application_id,recruiter['recruiter_id'],when,fmt,place); flash('Interview saved and Student notified.','success'); return redirect(url_for('applicant.review',application_id=application_id))
        except ValueError as e: flash(str(e),'error')
    return render_template('interview/form.html',application=item,interview=existing)
