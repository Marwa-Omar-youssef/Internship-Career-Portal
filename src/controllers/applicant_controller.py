from flask import Blueprint,Response,render_template,request,session,redirect,url_for,flash,abort
from src.models.applicant_export import ApplicantExport
from src.models.application import Application
from src.models.recruiter import Recruiter
from src.models.job_listing import JobListing
from src.models.evaluation_note import EvaluationNote
from src.models.interview import Interview
from src.models.student import Student
from src.core.business_rules import (
    APPLICATION_STATUSES, APPLICATION_TRANSITIONS, MAX_RECRUITER_TEXT_LENGTH,
    REVIEW_GROUP_ORDER, group_applications,
)
bp=Blueprint('applicant',__name__)


def missing_profile_redirect():
    flash('Complete your company profile before managing applicants.','error')
    return redirect(url_for('profile.recruiter_profile'))


def recruiter_text(field,label,required=False):
    """Trimmed note or feedback text, limited so the database never rejects it."""
    text=request.form.get(field,'').strip()
    if required and not text: raise ValueError(f'{label} cannot be empty.')
    if len(text)>MAX_RECRUITER_TEXT_LENGTH:
        raise ValueError(f'{label} must be {MAX_RECRUITER_TEXT_LENGTH} characters or fewer.')
    return text


@bp.route('/recruiter/applicants/<int:listing_id>')
def board(listing_id):
    recruiter=Recruiter.by_user(session['user_id'])
    if not recruiter: return missing_profile_redirect()
    if not JobListing.owned(listing_id,recruiter['recruiter_id']): abort(404)
    status=request.args.get('status')
    if status not in APPLICATION_STATUSES: status=None
    applications=Application.board(listing_id,recruiter['recruiter_id'],status)
    return render_template('applicant/board.html',listing=JobListing.get(listing_id),applications=applications,groups=group_applications(applications),statuses=APPLICATION_STATUSES,selected_status=status)
@bp.route('/recruiter/applicants/<int:listing_id>/export.csv')
def export_csv(listing_id):
    """FR-25 (SRS v2.0): download the listing's applicants as CSV (no private notes)."""
    recruiter=Recruiter.by_user(session['user_id'])
    if not recruiter: return missing_profile_redirect()
    if not JobListing.owned(listing_id,recruiter['recruiter_id']): abort(404)
    csv_text=ApplicantExport.to_csv(Application.board(listing_id,recruiter['recruiter_id']))
    return Response(csv_text,mimetype='text/csv',headers={
        'Content-Disposition':f'attachment; filename="{ApplicantExport.file_name(listing_id)}"',
        'Cache-Control':'no-store'})
@bp.route('/recruiter/applications/<int:application_id>',methods=['GET','POST'])
def review(application_id):
    recruiter=Recruiter.by_user(session['user_id'])
    if not recruiter: return missing_profile_redirect()
    item=Application.owned(application_id,recruiter['recruiter_id'])
    if not item: abort(404)
    if request.method=='POST':
        try:
            action=request.form.get('action')
            if action=='status': Application.update_status(application_id,recruiter['recruiter_id'],request.form.get('status',''))
            elif action=='group': Application.update_group(application_id,recruiter['recruiter_id'],request.form.get('review_group',''))
            elif action=='feedback': Application.feedback(application_id,recruiter['recruiter_id'],recruiter_text('feedback','Feedback'))
            elif action=='note': EvaluationNote.add(application_id,recruiter['recruiter_id'],recruiter_text('note','Note',required=True))
            else:
                raise ValueError('Invalid application update action.')
            flash('Application updated.','success')
        except ValueError as e: flash(str(e),'error')
        return redirect(url_for('applicant.review',application_id=application_id))
    return render_template(
        'applicant/review.html', application=item,
        available_statuses=sorted(APPLICATION_TRANSITIONS.get(item['status'], set()) - {'Interview Scheduled'}),
        review_groups=REVIEW_GROUP_ORDER,
        # FR-11: the applicant's profile, including the skills recorded for FR-03.
        applicant_skills=Student.skills(item['student_id']) if item.get('student_id') else [],
        notes=EvaluationNote.for_application(application_id,recruiter['recruiter_id']),
        interview=Interview.by_application(application_id),
        max_text_length=MAX_RECRUITER_TEXT_LENGTH,
    )
