from flask import Blueprint,render_template,session
from src.models.student import Student
from src.models.application import Application
from src.models.notification import Notification
bp=Blueprint('student',__name__)
@bp.route('/student')
def dashboard():
    student=Student.by_user(session['user_id'])
    return render_template('student/dashboard.html',student=student,applications=Application.for_student(student['student_id'])[:5],notifications=Notification.all(session['user_id'])[:5],resumes=Student.resumes(student['student_id']))
