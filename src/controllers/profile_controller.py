from datetime import date
from pathlib import Path
from uuid import uuid4
from flask import Blueprint,render_template,request,redirect,url_for,session,flash,current_app,send_file,abort
from werkzeug.utils import secure_filename
from src.models.student import Student
from src.models.recruiter import Recruiter
from src.models.skill import Skill
from src.models.user import User
bp=Blueprint('profile',__name__)
@bp.route('/student/profile',methods=['GET','POST'])
def student_profile():
    student=Student.by_user(session['user_id']); skills=Skill.all()
    if request.method=='POST':
        year=request.form.get('graduation_year','').strip()
        try: year=int(year) if year else None
        except ValueError: year=None
        if year and not 1901<=year<=2155: flash('Enter a valid graduation year.','error')
        else:
            Student.update(student['student_id'],{'university':request.form.get('university','').strip(),'major':request.form.get('major','').strip(),'graduation_year':year,'career_interests':request.form.get('career_interests','').strip()},[int(x) for x in request.form.getlist('skill_ids') if x.isdigit()])
            upload=request.files.get('resume')
            if upload and upload.filename:
                if not upload.filename.lower().endswith('.pdf'): flash('Résumé must be a PDF file.','error')
                else:
                    upload.stream.seek(0,2); size=upload.stream.tell(); upload.stream.seek(0)
                    if size>5*1024*1024: flash('Résumé must be 5 MB or smaller.','error')
                    elif size==0: flash('Résumé file is empty.','error')
                    elif upload.stream.read(5)!=b'%PDF-': flash('The uploaded file is not a valid PDF.','error')
                    else:
                        upload.stream.seek(0); directory=Path(current_app.config['UPLOAD_FOLDER']); directory.mkdir(parents=True,exist_ok=True)
                        original=secure_filename(upload.filename) or 'resume.pdf'; stored=f'{uuid4().hex}.pdf'; path=directory/stored; upload.save(path)
                        Student.add_resume(student['student_id'],original,str(path))
            flash('Profile saved.','success'); return redirect(url_for('profile.student_profile'))
    student['skills']=Student.skills(student['student_id']); student['resumes']=Student.resumes(student['student_id'])
    return render_template('student/profile.html',student=student,skills=skills)
@bp.route('/recruiter/profile',methods=['GET','POST'])
def recruiter_profile():
    recruiter=Recruiter.by_user(session['user_id'])
    if request.method=='POST':
        data={k:request.form.get(k,'').strip() for k in ('company_name','industry','description','contact_information')}
        if not data['company_name']: flash('Company name is required.','error')
        else: Recruiter.update(recruiter['recruiter_id'],data); flash('Company profile saved.','success'); return redirect(url_for('recruiter.dashboard'))
    return render_template('recruiter/profile.html',recruiter=recruiter)
@bp.route('/resume/<int:resume_id>')
def download_resume(resume_id):
    if session.get('role')=='Student':
        student=Student.by_user(session['user_id']); from src.models.resume import Resume
        resume=Resume.by_id(resume_id)
        if not resume or resume['student_id']!=student['student_id']: abort(404)
    else:
        recruiter=Recruiter.by_user(session['user_id'])
        from src.core.db_singleton import query
        resume=query("SELECT r.* FROM resumes r JOIN applications a USING(resume_id) JOIN job_listings j USING(listing_id) WHERE r.resume_id=%s AND j.recruiter_id=%s",(resume_id,recruiter['recruiter_id']),one=True)
        if not resume: abort(404)
    return send_file(resume['file_path'],as_attachment=True,download_name=resume['file_name'])
