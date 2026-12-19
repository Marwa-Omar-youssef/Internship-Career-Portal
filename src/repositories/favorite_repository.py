from src.core.db_singleton import query, execute


class FavoriteRepository:
    @staticmethod
    def for_student(student_id):
        return query("SELECT f.*,j.title,j.status listing_status,j.deadline,r.company_name FROM favorites f JOIN job_listings j USING(listing_id) JOIN recruiters r USING(recruiter_id) WHERE f.student_id=%s ORDER BY f.saved_at DESC", (student_id,), all=True)

    @staticmethod
    def find(student_id, listing_id):
        return query("SELECT favorite_id FROM favorites WHERE student_id=%s AND listing_id=%s", (student_id, listing_id), one=True)

    @staticmethod
    def delete(favorite_id):
        execute("DELETE FROM favorites WHERE favorite_id=%s", (favorite_id,))

    @staticmethod
    def insert_if_open(student_id, listing_id):
        """Save only a published listing whose deadline has not passed; returns rows saved."""
        return execute("INSERT IGNORE INTO favorites (student_id,listing_id) SELECT %s,listing_id FROM job_listings WHERE listing_id=%s AND status='Published' AND deadline>=CURDATE()", (student_id, listing_id))[1]
