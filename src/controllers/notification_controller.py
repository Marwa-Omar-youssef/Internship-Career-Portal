from flask import Blueprint,render_template,session,redirect,url_for,request,flash
from src.models.notification import Notification
bp=Blueprint('notification',__name__)
@bp.route('/notifications')
def index():
    notifications=Notification.all(session['user_id'])
    return render_template('notification/list.html',notifications=notifications,unread_count=Notification.unread_count(notifications))
@bp.post('/notifications/<int:notification_id>/read')
def mark_read(notification_id): Notification.mark_read(notification_id,session['user_id']); return redirect(request.referrer or url_for('notification.index'))
@bp.post('/notifications/read-all')
def mark_all_read():
    """FR-22 (SRS v2.0): mark every notification of the current user as read."""
    changed=Notification.mark_all_read(session['user_id'])
    flash(f'{changed} notification(s) marked as read.' if changed else 'No unread notifications.','success')
    return redirect(url_for('notification.index'))
