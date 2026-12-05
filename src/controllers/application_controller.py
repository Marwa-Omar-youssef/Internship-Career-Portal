from datetime import date
from flask import Blueprint,render_template,request,session,redirect,url_for,flash,abort
from src.models.application import Application
from src.models.student import Student
from src.models.job_listing import JobListing
from src.models.resume import Resume
bp=Blueprint('application',__name__)
@bp.route('/opportunities/<int:listing_id>/apply',methods=['GET','POST'])
def apply(listing_id):
    student=Student.by_user(session['user_id']); listing=JobListing.get(listing_id)
    if (not listing or listing['status'] != 'Published'
            or str(listing['deadline']) < date.today().isoformat()):
        abort(404)
    resumes=Student.resumes(student['student_id'])
    if not resumes: flash('Upload a PDF résumé to your profile before applying.','error'); return redirect(url_for('profile.student_profile'))
    if Application.exists(student['student_id'],listing_id): flash('You have already applied to this opportunity.','error'); return redirect(url_for('opportunity.details',listing_id=listing_id))
    if request.method=='POST':
        if request.form.get('confirm')!='yes': return redirect(url_for('opportunity.details',listing_id=listing_id))
        resume=Resume.by_id(request.form.get('resume_id')) if request.form.get('resume_id','').isdigit() else None
        if not resume or resume['student_id']!=student['student_id']: flash('Choose one of your uploaded résumés.','error')
        else:
            try: Application.submit(student['student_id'],listing_id,resume['resume_id']); flash('Application submitted.','success'); return redirect(url_for('application.mine'))
            except ValueError as e: flash(str(e),'error')
    return render_template('application/confirm.html',listing=listing,resumes=resumes)
@bp.route('/my-applications')
def mine():
    student=Student.by_user(session['user_id']); return render_template('application/my_applications.html',applications=Application.for_student(student['student_id']))
@bp.post('/my-applications/<int:application_id>/withdraw')
def withdraw(application_id):
    student=Student.by_user(session['user_id'])
    try: Application.withdraw(application_id,student['student_id']); flash('Application withdrawn.','success')
    except ValueError as e: flash(str(e),'error')
    return redirect(url_for('application.mine'))
