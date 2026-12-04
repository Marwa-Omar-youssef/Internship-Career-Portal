from flask import Blueprint,render_template,request,redirect,url_for,session,flash
from src.models.user import User
from src.models.student import Student
from src.models.recruiter import Recruiter
from src.core.security import verify_password
bp=Blueprint('auth',__name__)
@bp.route('/register',methods=['GET','POST'])
def register():
    if request.method=='POST':
        name=request.form.get('name','').strip(); email=request.form.get('email','').strip().lower(); password=request.form.get('password',''); role=request.form.get('role','')
        if not name or len(name)>100 or not email or len(email)>150 or len(password)<8 or role not in ('Student','Recruiter'):
            flash('Enter a name, valid email, password of at least 8 characters, and account type.','error')
        elif User.get_by_email(email): flash('That email address is already registered.','error')
        else:
            uid=User.create(name,email,password,role)
            if role=='Student': Student.create(uid)
            else: Recruiter.create(uid,request.form.get('company_name','').strip() or name)
            flash('Account created. Please log in.','success'); return redirect(url_for('auth.login'))
    return render_template('auth/register.html')
@bp.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        user=User.get_by_email(request.form.get('email','').strip().lower())
        if not user or not verify_password(request.form.get('password',''),user['password_hash']): flash('Email or password is incorrect.','error')
        else:
            session.clear(); session['user_id']=user['user_id']; session['role']=user['role']; session['name']=user['name']
            return redirect(url_for('student.dashboard' if user['role']=='Student' else 'recruiter.dashboard'))
    return render_template('auth/login.html')
@bp.route('/logout',methods=['POST'])
def logout(): session.clear(); flash('You have logged out.','success'); return redirect(url_for('auth.login'))
