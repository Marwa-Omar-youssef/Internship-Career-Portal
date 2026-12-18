from src.core.db_singleton import query,execute
class Favorite:
    @staticmethod
    def all(student_id): return query("SELECT f.*,j.title,j.status listing_status,j.deadline,r.company_name FROM favorites f JOIN job_listings j USING(listing_id) JOIN recruiters r USING(recruiter_id) WHERE f.student_id=%s ORDER BY f.saved_at DESC",(student_id,),all=True)
    @staticmethod
    def toggle(student_id,listing_id):
        """Save or remove a favorite (FR-15). Returns True when saved, False when removed.

        Only listings a Student can find (published, deadline not passed) can be saved;
        a saved listing can always be removed, even after it closes or expires.
        """
        existing=query("SELECT favorite_id FROM favorites WHERE student_id=%s AND listing_id=%s",(student_id,listing_id),one=True)
        if existing: execute("DELETE FROM favorites WHERE favorite_id=%s",(existing['favorite_id'],)); return False
        saved=execute("INSERT IGNORE INTO favorites (student_id,listing_id) SELECT %s,listing_id FROM job_listings WHERE listing_id=%s AND status='Published' AND deadline>=CURDATE()",(student_id,listing_id))[1]
        if not saved: raise ValueError('Only open, published opportunities can be saved.')
        return True
