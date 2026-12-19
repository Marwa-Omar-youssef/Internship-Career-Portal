from src.core.db_singleton import query
class Resume:
    @staticmethod
    def by_id(resume_id): return query("SELECT * FROM resumes WHERE resume_id=%s",(resume_id,),one=True)

    @staticmethod
    def for_recruiter(resume_id, recruiter_id):
        """Return a résumé only if it was submitted to one of this recruiter's listings.

        The same résumé can be attached to several applications for the same
        recruiter, so LIMIT 1 keeps the result to a single row.
        """
        return query(
            "SELECT r.* FROM resumes r JOIN applications a USING(resume_id) "
            "JOIN job_listings j USING(listing_id) "
            "WHERE r.resume_id=%s AND j.recruiter_id=%s LIMIT 1",
            (resume_id, recruiter_id), one=True,
        )
