from flask import Blueprint,render_template,session,redirect,url_for,request
from src.models.notification import Notification
bp=Blueprint('notification',__name__)
@bp.route('/notifications')
def index(): return render_template('notification/list.html',notifications=Notification.all(session['user_id']))
@bp.post('/notifications/<int:notification_id>/read')
def mark_read(notification_id): Notification.mark_read(notification_id,session['user_id']); return redirect(request.referrer or url_for('notification.index'))
