from datetime import date, datetime  # ADDED
from src.core.db_singleton import query, execute, Database
from src.core.business_rules import APPLICATION_TRANSITIONS as TRANSITIONS, REVIEW_GROUPS, can_student_withdraw
from mysql.connector.errors import IntegrityError
class Application:
    @staticmethod
    def for_student(student_id):
        return query("SELECT a.*,j.title,j.listing_id,j.status listing_status,j.deadline,r.company_name,i.date_time interview_date,i.format interview_format,i.location_or_link interview_location FROM applications a JOIN job_listings j USING(listing_id) JOIN recruiters r USING(recruiter_id) LEFT JOIN interviews i USING(application_id) WHERE a.student_id=%s ORDER BY a.submitted_at DESC",(student_id,),all=True)
    @staticmethod
    def exists(student_id,listing_id): return bool(query("SELECT application_id FROM applications WHERE student_id=%s AND listing_id=%s",(student_id,listing_id),one=True))
    # ADDED: deadline check (used by the details page and the unit tests)
    @staticmethod
    def deadline_passed(deadline):
        """True if the deadline date is before today."""
        if isinstance(deadline, datetime):
            deadline = deadline.date()
        elif isinstance(deadline, str):
            deadline = date.fromisoformat(deadline[:10])
        return deadline is not None and deadline < date.today()
    @staticmethod
    def submit(student_id,listing_id,resume_id):
        conn=Database.get_connection(); cur=conn.cursor()
        try:
            cur.execute("SELECT j.recruiter_id FROM job_listings j JOIN resumes r ON r.resume_id=%s AND r.student_id=%s WHERE j.listing_id=%s AND j.status='Published' AND j.deadline>=CURDATE()",(resume_id,student_id,listing_id))
            row=cur.fetchone()
            if not row: raise ValueError('This listing is closed, expired, or the résumé is invalid.')
            recruiter_id=row[0]
            # ADDED: duplicate application check
            cur.execute("SELECT 1 FROM applications WHERE student_id=%s AND listing_id=%s",(student_id,listing_id))
            if cur.fetchone(): raise ValueError('You have already applied to this opportunity.')
            cur.execute("INSERT INTO applications (student_id,listing_id,resume_id) VALUES (%s,%s,%s)",(student_id,listing_id,resume_id)); app_id=cur.lastrowid
            cur.execute("INSERT INTO notifications (user_id,message) SELECT user_id,%s FROM recruiters WHERE recruiter_id=%s",(f'New application received for listing #{listing_id}.',recruiter_id))
            conn.commit(); return app_id
        except IntegrityError as error:
            conn.rollback()
            if getattr(error, 'errno', None) == 1062:
                raise ValueError('You have already applied to this opportunity.') from error
            raise
        except Exception: conn.rollback(); raise
        finally: cur.close(); conn.close()
    @staticmethod
    def owned(application_id,recruiter_id):
        return query("SELECT a.*,j.title,j.listing_id,s.student_id,u.name student_name,u.email student_email,s.university,s.major,s.graduation_year,s.career_interests,r.file_path,r.file_name FROM applications a JOIN job_listings j USING(listing_id) JOIN students s USING(student_id) JOIN users u USING(user_id) JOIN resumes r USING(resume_id) WHERE a.application_id=%s AND j.recruiter_id=%s",(application_id,recruiter_id),one=True)
    @staticmethod
    def board(listing_id,recruiter_id,status=None):
        sql="SELECT a.*,u.name student_name,u.email student_email,s.university,s.major,r.file_name,r.file_path FROM applications a JOIN job_listings j USING(listing_id) JOIN students s USING(student_id) JOIN users u USING(user_id) JOIN resumes r USING(resume_id) WHERE j.listing_id=%s AND j.recruiter_id=%s"; args=[listing_id,recruiter_id]
        if status: sql+=" AND a.status=%s"; args.append(status)
        sql+=" ORDER BY a.submitted_at DESC"; return query(sql,tuple(args),all=True)
    @staticmethod
    def update_status(application_id,recruiter_id,new_status):
        # Interview Scheduled is reached only by the interview workflow (FR-13),
        # which writes the interview record and status in the same transaction.
        if new_status == 'Interview Scheduled':
            raise ValueError('Schedule an interview to move this application to Interview Scheduled.')
        conn=Database.get_connection(); cur=conn.cursor()
        try:
            cur.execute("SELECT a.status,a.student_id,j.title FROM applications a JOIN job_listings j USING(listing_id) WHERE a.application_id=%s AND j.recruiter_id=%s FOR UPDATE",(application_id,recruiter_id)); row=cur.fetchone()
            if not row: raise ValueError('Application not found or not owned by you.')
            if new_status not in TRANSITIONS.get(row[0],set()): raise ValueError(f'Cannot change status from {row[0]} to {new_status}.')
            cur.execute("UPDATE applications SET status=%s WHERE application_id=%s",(new_status,application_id))
            cur.execute("INSERT INTO notifications (user_id,message) SELECT user_id,%s FROM students WHERE student_id=%s",(f'Your application for {row[2]} is now {new_status}.',row[1]))
            conn.commit()
        except Exception: conn.rollback(); raise
        finally: cur.close(); conn.close()
    @staticmethod
    def withdraw(application_id,student_id):
        conn=Database.get_connection(); cur=conn.cursor()
        try:
            cur.execute(
                "SELECT a.status,j.title,j.recruiter_id,u.user_id "
                "FROM applications a JOIN job_listings j USING(listing_id) "
                "JOIN recruiters r USING(recruiter_id) JOIN users u USING(user_id) "
                "WHERE a.application_id=%s AND a.student_id=%s FOR UPDATE",
                (application_id,student_id),
            )
            row=cur.fetchone()
            if not row or not can_student_withdraw(row[0]):
                raise ValueError('Only your Submitted or Under Review applications can be withdrawn.')
            cur.execute("UPDATE applications SET status='Withdrawn' WHERE application_id=%s",(application_id,))
            cur.execute(
                "INSERT INTO notifications (user_id,message) VALUES (%s,%s)",
                (row[3],f'An application for {row[1]} was withdrawn.'),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close(); conn.close()

    @staticmethod
    def update_group(application_id, recruiter_id, group):
        if group not in REVIEW_GROUPS:
            raise ValueError('Invalid review group.')

        owned = query(
            "SELECT a.application_id FROM applications a "
            "JOIN job_listings j USING(listing_id) "
            "WHERE a.application_id=%s AND j.recruiter_id=%s",
            (application_id, recruiter_id),
            one=True,
        )

        if not owned:
            raise ValueError('Application not found or not owned by you.')

        execute(
            "UPDATE applications a "
            "JOIN job_listings j USING(listing_id) "
            "SET a.review_group=%s "
            "WHERE a.application_id=%s AND j.recruiter_id=%s",
            (group, application_id, recruiter_id),
        )

    @staticmethod
    def feedback(application_id, recruiter_id, text):
        owned = query(
            "SELECT a.application_id FROM applications a "
            "JOIN job_listings j USING(listing_id) "
            "WHERE a.application_id=%s AND j.recruiter_id=%s",
            (application_id, recruiter_id),
            one=True,
        )

        if not owned:
            raise ValueError('Application not found or not owned by you.')

        execute(
            "UPDATE applications a "
            "JOIN job_listings j USING(listing_id) "
            "SET a.student_feedback=%s "
            "WHERE a.application_id=%s AND j.recruiter_id=%s",
            (text, application_id, recruiter_id),
        )
