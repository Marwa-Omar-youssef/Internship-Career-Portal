from datetime import date
from flask import Blueprint,render_template,request,redirect,url_for,session,flash,abort
from src.models.job_listing import JobListing
from src.models.skill import Skill
from src.models.recruiter import Recruiter
bp=Blueprint('listing',__name__)
@bp.route('/recruiter/listings')
def listings():
    recruiter=Recruiter.by_user(session['user_id'])
    if not recruiter: abort(404)
    return render_template('listing/list.html',listings=JobListing.owned_all(recruiter['recruiter_id']))
@bp.route('/recruiter/listings/new',methods=['GET','POST'])
@bp.route('/recruiter/listings/<int:listing_id>/edit',methods=['GET','POST'])
def form(listing_id=None):
    recruiter=Recruiter.by_user(session['user_id'])
    if not recruiter: abort(404)
    listing=JobListing.owned(listing_id,recruiter['recruiter_id']) if listing_id else None
    if listing_id and not listing: abort(404)
    if listing and listing['status']=='Closed':
        flash('Closed listings cannot be edited or published again.','error')
        return redirect(url_for('listing.listings'))
    skills=Skill.all()
    selected=[s['skill_id'] for s in JobListing.skills(listing_id)] if listing_id else []
    form_values={}
    if request.method=='POST':
        form_values=request.form.to_dict()
        values=[request.form.get(k,'').strip() for k in ('title','description','requirements','opportunity_type','location','work_mode','duration','deadline')]
        title,description,requirements,optype,location,mode,duration,deadline=values
        try: parsed=date.fromisoformat(deadline)
        except ValueError: parsed=None
        errors=[]
        if not all((title,description,requirements,location,optype,mode,parsed)):
            errors.append('Complete all required fields with valid listing details.')
        if len(title)>150 or len(location)>100 or len(duration)>50:
            errors.append('Title, location, or duration exceeds its allowed length.')
        if optype not in ('Internship','Entry-level Job') or mode not in ('On-site','Remote','Hybrid'):
            errors.append('Choose a valid opportunity type and work mode.')
        try:
            requested_skill_ids={int(value) for value in request.form.getlist('skill_ids')}
        except ValueError:
            requested_skill_ids=set()
            errors.append('Choose valid required skills.')
        valid_skill_ids={skill['skill_id'] for skill in skills}
        if not requested_skill_ids.issubset(valid_skill_ids):
            errors.append('Choose valid required skills.')

        if parsed and parsed < date.today():
            errors.append('The application deadline must be today or later.')

        if errors:
            for error in dict.fromkeys(errors): flash(error,'error')
            selected=sorted(requested_skill_ids & valid_skill_ids)
        else:
            data=(title,description,requirements,optype,location,mode,duration or None,parsed)
            action=request.form.get('action', 'draft')
            if action not in ('draft', 'publish'):
                flash('Invalid listing action. Please try again.','error')
            elif listing and action=='draft' and listing['status']=='Published':
                flash('Published listings cannot be moved back to Draft. Save your changes as published, or close the listing.','error')
            else:
                status='Published' if action=='publish' else 'Draft'
                try:
                    JobListing.save(recruiter['recruiter_id'],data,sorted(requested_skill_ids),listing_id,status)
                except ValueError as error:
                    flash(str(error),'error')
                    return redirect(url_for('listing.listings'))
                flash('Listing published.' if status=='Published' else 'Draft saved.','success')
                return redirect(url_for('listing.listings'))
    return render_template('listing/form.html',listing=listing,skills=skills,selected=selected,form_values=form_values)
@bp.post('/recruiter/listings/<int:listing_id>/close')
def close(listing_id):
    recruiter=Recruiter.by_user(session['user_id'])
    if not recruiter: abort(404)
    if not JobListing.owned(listing_id,recruiter['recruiter_id']): abort(404)
    JobListing.close(listing_id,recruiter['recruiter_id'])
    flash('Listing closed.','success'); return redirect(url_for('listing.listings'))
@bp.post('/recruiter/listings/<int:listing_id>/duplicate')
def duplicate(listing_id):
    """FR-24 (SRS v2.0): copy a listing as a new Draft, then open it for editing."""
    recruiter=Recruiter.by_user(session['user_id'])
    if not recruiter: abort(404)
    try: new_id=JobListing.duplicate(listing_id,recruiter['recruiter_id'])
    except ValueError: abort(404)
    flash('Listing copied as a new draft. Review it, then save or publish.','success')
    return redirect(url_for('listing.form',listing_id=new_id))
