from datetime import date
from flask import Blueprint,render_template,request,session,redirect,url_for,flash,abort
from src.models.job_listing import JobListing
from src.models.student import Student
from src.models.favorite import Favorite
from src.models.application import Application
bp=Blueprint('opportunity',__name__)
@bp.route('/opportunities')
def index():
    sid=None
    if session.get('role')=='Student': sid=Student.by_user(session['user_id'])['student_id']
    return render_template('opportunity/list.html',listings=JobListing.search(request.args,sid),filters=request.args)
@bp.route('/opportunities/<int:listing_id>')
def details(listing_id):
    listing=JobListing.get(listing_id)
    if not listing: abort(404)
    student=Student.by_user(session['user_id']) if session.get('role')=='Student' else None
    already_applied = bool(student) and Application.exists(student['student_id'], listing_id)
    unavailable = listing['status'] != 'Published' or str(listing['deadline']) < date.today().isoformat()
    if unavailable:
        # Closed or expired listings stay visible only to students who saved or applied to them (FR-15, FR-10).
        saved = bool(student) and any(f['listing_id'] == listing_id for f in Favorite.all(student['student_id']))
        if not saved and not already_applied: abort(404)
    return render_template('opportunity/details.html',listing=listing,skills=JobListing.skills(listing_id),student=student,already_applied=already_applied)
@bp.post('/opportunities/<int:listing_id>/favorite')
def toggle_favorite(listing_id):
    student=Student.by_user(session['user_id'])
    try:
        saved=Favorite.toggle(student['student_id'],listing_id)
        flash('Opportunity saved.' if saved else 'Opportunity removed from favorites.','success')
    except ValueError as e: flash(str(e),'error')
    return redirect(request.referrer or url_for('opportunity.index'))
@bp.route('/favorites')
def favorites():
    student=Student.by_user(session['user_id']); listings=Favorite.all(student['student_id'])
    return render_template('opportunity/favorites.html',listings=listings,closing_soon=Favorite.closing_soon(listings))
