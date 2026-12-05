from datetime import date
from flask import Blueprint,render_template,request,session,redirect,url_for,flash,abort
from src.models.job_listing import JobListing
from src.models.student import Student
from src.models.favorite import Favorite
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
    unavailable = listing['status'] != 'Published' or str(listing['deadline']) < date.today().isoformat()
    if unavailable:
        from src.core.db_singleton import query
        saved=query("SELECT favorite_id FROM favorites WHERE student_id=%s AND listing_id=%s",(student['student_id'],listing_id),one=True) if student else None
        applied=__import__('src.models.application',fromlist=['Application']).Application.exists(student['student_id'],listing_id) if student else False
        if not saved and not applied: abort(404)
    return render_template('opportunity/details.html',listing=listing,skills=JobListing.skills(listing_id),student=student,already_applied=False if not student else __import__('src.models.application',fromlist=['Application']).Application.exists(student['student_id'],listing_id))
@bp.post('/opportunities/<int:listing_id>/favorite')
def toggle_favorite(listing_id):
    student=Student.by_user(session['user_id']); saved=Favorite.toggle(student['student_id'],listing_id)
    flash('Opportunity saved.' if saved else 'Opportunity removed from favorites.','success'); return redirect(request.referrer or url_for('opportunity.index'))
@bp.route('/favorites')
def favorites():
    student=Student.by_user(session['user_id']); return render_template('opportunity/favorites.html',listings=Favorite.all(student['student_id']))
