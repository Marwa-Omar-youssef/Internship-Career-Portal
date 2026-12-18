from src.core.db_singleton import query, execute


class EvaluationNoteRepository:
    @staticmethod
    def add_if_owned(application_id, recruiter_id, content):
        """Insert the note only if the application belongs to this recruiter's listing."""
        return execute("INSERT INTO evaluation_notes (application_id,recruiter_id,content) SELECT %s,%s,%s WHERE EXISTS (SELECT 1 FROM applications a JOIN job_listings j USING(listing_id) WHERE a.application_id=%s AND j.recruiter_id=%s)", (application_id, recruiter_id, content, application_id, recruiter_id))[0]

    @staticmethod
    def for_application(application_id, recruiter_id):
        return query("SELECT * FROM evaluation_notes WHERE application_id=%s AND recruiter_id=%s ORDER BY created_at DESC", (application_id, recruiter_id), all=True)
