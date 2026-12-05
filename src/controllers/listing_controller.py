from datetime import date
from flask import Blueprint,render_template,request,redirect,url_for,session,flash,abort
from src.models.job_listing import JobListing
from src.models.skill import Skill
from src.models.recruiter import Recruiter
bp=Blueprint('listing',__name__)
@bp.route('/recruiter/listings')
def listings():
    recruiter=Recruiter.by_user(session['user_id']); return render_template('listing/list.html',listings=JobListing.owned_all(recruiter['recruiter_id']))
@bp.route('/recruiter/listings/new',methods=['GET','POST'])
@bp.route('/recruiter/listings/<int:listing_id>/edit',methods=['GET','POST'])
def form(listing_id=None):
    recruiter=Recruiter.by_user(session['user_id']); listing=JobListing.owned(listing_id,recruiter['recruiter_id']) if listing_id else None
    if listing_id and not listing: abort(404)
    skills=Skill.all(); selected=[s['skill_id'] for s in JobListing.skills(listing_id)] if listing_id else []
    if request.method=='POST':
        values=[request.form.get(k,'').strip() for k in ('title','description','requirements','opportunity_type','location','work_mode','duration','deadline')]
        title,description,requirements,optype,location,mode,duration,deadline=values
        try: parsed=date.fromisoformat(deadline)
        except ValueError: parsed=None
        if not all((title,description,requirements,location,optype,mode,parsed)) or len(title)>150 or len(location)>100 or optype not in ('Internship','Entry-level Job') or mode not in ('On-site','Remote','Hybrid'):
            flash('Complete all required fields with valid listing details.','error')
        elif parsed < date.today(): flash('The application deadline must be today or later.','error')
        else:
            data=(title,description,requirements,optype,location,mode,duration or None,parsed)
            action=request.form.get('action', 'draft')
            if action not in ('draft', 'publish'):
                flash('Invalid listing action. Please try again.','error')
                return render_template('listing/form.html',listing=listing,skills=skills,selected=selected)
            status='Published' if action=='publish' else 'Draft'
            lid=JobListing.save(recruiter['recruiter_id'],data,[int(x) for x in request.form.getlist('skill_ids') if x.isdigit()],listing_id,status)
            flash('Listing saved.','success'); return redirect(url_for('listing.listings'))
    return render_template('listing/form.html',listing=listing,skills=skills,selected=selected)
@bp.post('/recruiter/listings/<int:listing_id>/close')
def close(listing_id):
    recruiter=Recruiter.by_user(session['user_id'])
    if not JobListing.owned(listing_id,recruiter['recruiter_id']): abort(404)
    from src.core.db_singleton import execute
    execute("UPDATE job_listings SET status='Closed' WHERE listing_id=%s",(listing_id,)); flash('Listing closed.','success'); return redirect(url_for('listing.listings'))
