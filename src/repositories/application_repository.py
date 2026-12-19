from src.core.db_singleton import query, execute


class ApplicationRepository:
    @staticmethod
    def for_student(student_id):
        return query("SELECT a.*,j.title,j.listing_id,j.status listing_status,j.deadline,r.company_name,i.date_time interview_date,i.format interview_format,i.location_or_link interview_location FROM applications a JOIN job_listings j USING(listing_id) JOIN recruiters r USING(recruiter_id) LEFT JOIN interviews i USING(application_id) WHERE a.student_id=%s ORDER BY a.submitted_at DESC", (student_id,), all=True)

    @staticmethod
    def exists(student_id, listing_id):
        return bool(query("SELECT application_id FROM applications WHERE student_id=%s AND listing_id=%s", (student_id, listing_id), one=True))

    @staticmethod
    def owned(application_id, recruiter_id):
        return query("SELECT a.*,j.title,j.listing_id,s.student_id,u.name student_name,u.email student_email,s.university,s.major,s.graduation_year,s.career_interests,r.file_path,r.file_name FROM applications a JOIN job_listings j USING(listing_id) JOIN students s USING(student_id) JOIN users u USING(user_id) JOIN resumes r USING(resume_id) WHERE a.application_id=%s AND j.recruiter_id=%s", (application_id, recruiter_id), one=True)

    @staticmethod
    def board(listing_id, recruiter_id, status=None):
        sql = "SELECT a.*,u.name student_name,u.email student_email,s.university,s.major,r.file_name,r.file_path FROM applications a JOIN job_listings j USING(listing_id) JOIN students s USING(student_id) JOIN users u USING(user_id) JOIN resumes r USING(resume_id) WHERE j.listing_id=%s AND j.recruiter_id=%s"; args = [listing_id, recruiter_id]
        if status: sql += " AND a.status=%s"; args.append(status)
        sql += " ORDER BY a.submitted_at DESC"; return query(sql, tuple(args), all=True)

    @staticmethod
    def is_owned(application_id, recruiter_id):
        return query(
            "SELECT a.application_id FROM applications a "
            "JOIN job_listings j USING(listing_id) "
            "WHERE a.application_id=%s AND j.recruiter_id=%s",
            (application_id, recruiter_id),
            one=True,
        )

    @staticmethod
    def set_review_group(application_id, recruiter_id, group):
        execute(
            "UPDATE applications a "
            "JOIN job_listings j USING(listing_id) "
            "SET a.review_group=%s "
            "WHERE a.application_id=%s AND j.recruiter_id=%s",
            (group, application_id, recruiter_id),
        )

    @staticmethod
    def set_feedback(application_id, recruiter_id, text):
        execute(
            "UPDATE applications a "
            "JOIN job_listings j USING(listing_id) "
            "SET a.student_feedback=%s "
            "WHERE a.application_id=%s AND j.recruiter_id=%s",
            (text, application_id, recruiter_id),
        )

    # ----- used inside the Application model's transactions -----
    @staticmethod
    def open_listing_recruiter(cursor, student_id, listing_id, resume_id):
        """(recruiter_id,) if the listing accepts applications and the résumé is the student's."""
        cursor.execute("SELECT j.recruiter_id FROM job_listings j JOIN resumes r ON r.resume_id=%s AND r.student_id=%s WHERE j.listing_id=%s AND j.status='Published' AND j.deadline>=CURDATE()", (resume_id, student_id, listing_id))
        return cursor.fetchone()

    @staticmethod
    def has_applied(cursor, student_id, listing_id):
        cursor.execute("SELECT 1 FROM applications WHERE student_id=%s AND listing_id=%s", (student_id, listing_id))
        return cursor.fetchone() is not None

    @staticmethod
    def insert(cursor, student_id, listing_id, resume_id):
        cursor.execute("INSERT INTO applications (student_id,listing_id,resume_id) VALUES (%s,%s,%s)", (student_id, listing_id, resume_id))
        return cursor.lastrowid

    @staticmethod
    def lock_for_recruiter(cursor, application_id, recruiter_id):
        """(status, student_id, listing title), locked until commit; None if not theirs."""
        cursor.execute("SELECT a.status,a.student_id,j.title FROM applications a JOIN job_listings j USING(listing_id) WHERE a.application_id=%s AND j.recruiter_id=%s FOR UPDATE", (application_id, recruiter_id))
        return cursor.fetchone()

    @staticmethod
    def lock_for_student(cursor, application_id, student_id):
        """(status, listing title, recruiter_id, recruiter's user_id), locked until commit."""
        cursor.execute(
            "SELECT a.status,j.title,j.recruiter_id,u.user_id "
            "FROM applications a JOIN job_listings j USING(listing_id) "
            "JOIN recruiters r USING(recruiter_id) JOIN users u USING(user_id) "
            "WHERE a.application_id=%s AND a.student_id=%s FOR UPDATE",
            (application_id, student_id),
        )
        return cursor.fetchone()

    @staticmethod
    def mark_interview_scheduled(cursor, application_id):
        cursor.execute("UPDATE applications SET status='Interview Scheduled' WHERE application_id=%s", (application_id,))

    @staticmethod
    def set_status(cursor, application_id, status):
        cursor.execute("UPDATE applications SET status=%s WHERE application_id=%s", (status, application_id))
