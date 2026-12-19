from datetime import datetime
from src.core.db_singleton import query,Database
from src.core.business_rules import can_schedule_interview
class Interview:
    @staticmethod
    def by_application(application_id): return query("SELECT * FROM interviews WHERE application_id=%s",(application_id,),one=True)
    @staticmethod
    def save(application_id,recruiter_id,date_time,fmt,location):
        if date_time <= datetime.now(): raise ValueError('Interview date and time must be in the future.')
        conn=Database.get_connection(); cur=conn.cursor()
        try:
            cur.execute("SELECT a.status,a.student_id,j.title FROM applications a JOIN job_listings j USING(listing_id) WHERE a.application_id=%s AND j.recruiter_id=%s FOR UPDATE",(application_id,recruiter_id)); row=cur.fetchone()
            if not row: raise ValueError('Application not found or not owned by you.')
            if not can_schedule_interview(row[0]): raise ValueError('Only shortlisted applications can be scheduled.')
            cur.execute("INSERT INTO interviews (application_id,date_time,format,location_or_link) VALUES (%s,%s,%s,%s) ON DUPLICATE KEY UPDATE date_time=VALUES(date_time),format=VALUES(format),location_or_link=VALUES(location_or_link)",(application_id,date_time,fmt,location))
            if row[0]=='Shortlisted': cur.execute("UPDATE applications SET status='Interview Scheduled' WHERE application_id=%s",(application_id,))
            cur.execute("INSERT INTO notifications (user_id,message) SELECT user_id,%s FROM students WHERE student_id=%s",(f'Interview scheduled or updated for {row[2]}.',row[1]))
            conn.commit()
        except Exception: conn.rollback(); raise
        finally: cur.close(); conn.close()
