from flask import Blueprint,render_template,request,session,redirect,url_for,flash,abort
from src.models.application import Application
from src.models.recruiter import Recruiter
from src.models.job_listing import JobListing
from src.models.evaluation_note import EvaluationNote
from src.core.business_rules import (
    APPLICATION_TRANSITIONS, REVIEW_GROUP_ORDER, group_applications,
)
bp=Blueprint('applicant',__name__)
@bp.route('/recruiter/applicants/<int:listing_id>')
def board(listing_id):
    recruiter=Recruiter.by_user(session['user_id'])
    if not JobListing.owned(listing_id,recruiter['recruiter_id']): abort(404)
    applications=Application.board(listing_id,recruiter['recruiter_id'],request.args.get('status') or None)
    return render_template('applicant/board.html',listing=JobListing.get(listing_id),applications=applications,groups=group_applications(applications))
@bp.route('/recruiter/applications/<int:application_id>',methods=['GET','POST'])
def review(application_id):
    recruiter=Recruiter.by_user(session['user_id']); item=Application.owned(application_id,recruiter['recruiter_id'])
    if not item: abort(404)
    if request.method=='POST':
        try:
            action=request.form.get('action')
            if action=='status': Application.update_status(application_id,recruiter['recruiter_id'],request.form.get('status',''))
            elif action=='group': Application.update_group(application_id,recruiter['recruiter_id'],request.form.get('review_group',''))
            elif action=='feedback': Application.feedback(application_id,recruiter['recruiter_id'],request.form.get('feedback','').strip())
            elif action=='note':
                text=request.form.get('note','').strip()
                if not text: raise ValueError('Note cannot be empty.')
                EvaluationNote.add(application_id,recruiter['recruiter_id'],text)
            else:
                raise ValueError('Invalid application update action.')
            flash('Application updated.','success')
        except ValueError as e: flash(str(e),'error')
        return redirect(url_for('applicant.review',application_id=application_id))
    from src.models.interview import Interview
    return render_template(
        'applicant/review.html', application=item,
        available_statuses=sorted(APPLICATION_TRANSITIONS.get(item['status'], set()) - {'Interview Scheduled'}),
        review_groups=REVIEW_GROUP_ORDER,
        notes=EvaluationNote.for_application(application_id,recruiter['recruiter_id']),
        interview=Interview.by_application(application_id),
    )
