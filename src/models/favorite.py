from src.core.db_singleton import query,execute
class Favorite:
    @staticmethod
    def all(student_id): return query("SELECT f.*,j.title,j.status listing_status,j.deadline,r.company_name FROM favorites f JOIN job_listings j USING(listing_id) JOIN recruiters r USING(recruiter_id) WHERE f.student_id=%s ORDER BY f.saved_at DESC",(student_id,),all=True)
    @staticmethod
    def toggle(student_id,listing_id):
        existing=query("SELECT favorite_id FROM favorites WHERE student_id=%s AND listing_id=%s",(student_id,listing_id),one=True)
        if existing: execute("DELETE FROM favorites WHERE favorite_id=%s",(existing['favorite_id'],)); return False
        execute("INSERT INTO favorites (student_id,listing_id) VALUES (%s,%s)",(student_id,listing_id)); return True
