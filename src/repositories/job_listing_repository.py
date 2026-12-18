from src.core.db_singleton import query, execute


class JobListingRepository:
    @staticmethod
    def search(filters=None, student_id=None):
        """Published listings whose deadline has not passed, filtered and sorted (FR-06/07)."""
        f = filters or {}; where = ["j.status='Published'", "j.deadline >= CURDATE()"]; args = []
        for key, col in [('q', None), ('type', 'j.opportunity_type'), ('location', 'j.location'), ('work_mode', 'j.work_mode')]:
            val = f.get(key)
            if val:
                if key == 'q':
                    where.append("(j.title LIKE %s OR j.description LIKE %s OR j.requirements LIKE %s OR r.company_name LIKE %s OR EXISTS (SELECT 1 FROM listing_skills ls JOIN skills sk USING(skill_id) WHERE ls.listing_id=j.listing_id AND sk.skill_name LIKE %s))")
                    args += [f'%{val}%'] * 5
                else: where.append(f"{col}=%s"); args.append(val)
        order = {'deadline': 'j.deadline ASC', 'oldest': 'j.published_at ASC'}.get(f.get('sort'), 'j.published_at DESC')
        sql = "SELECT j.*,r.company_name,(SELECT COUNT(*) FROM listing_skills WHERE listing_id=j.listing_id) skill_count" + (",EXISTS(SELECT 1 FROM favorites f WHERE f.listing_id=j.listing_id AND f.student_id=%s) is_favorite" if student_id else "") + " FROM job_listings j JOIN recruiters r USING(recruiter_id) WHERE " + " AND ".join(where) + " ORDER BY " + order
        if student_id: args = [student_id] + args
        return query(sql, tuple(args), all=True)

    @staticmethod
    def get(listing_id):
        return query("SELECT j.*,r.company_name,r.industry,r.description company_description,r.contact_information FROM job_listings j JOIN recruiters r USING(recruiter_id) WHERE j.listing_id=%s", (listing_id,), one=True)

    @staticmethod
    def skills(listing_id):
        return query("SELECT s.skill_id,s.skill_name FROM skills s JOIN listing_skills ls USING(skill_id) WHERE ls.listing_id=%s ORDER BY s.skill_name", (listing_id,), all=True)

    @staticmethod
    def owned(listing_id, recruiter_id):
        return query("SELECT * FROM job_listings WHERE listing_id=%s AND recruiter_id=%s", (listing_id, recruiter_id), one=True)

    @staticmethod
    def owned_all(recruiter_id):
        return query("SELECT * FROM job_listings WHERE recruiter_id=%s ORDER BY listing_id DESC", (recruiter_id,), all=True)

    @staticmethod
    def close(listing_id, recruiter_id):
        """Returns True when a row was changed."""
        return execute("UPDATE job_listings SET status='Closed' WHERE listing_id=%s AND recruiter_id=%s AND status<>'Closed'", (listing_id, recruiter_id))[1] > 0

    @staticmethod
    def skill_ids_for(listing_ids):
        """{listing_id: set of required skill ids} for the given listings (FR-21)."""
        result = {listing_id: set() for listing_id in listing_ids}
        if not listing_ids:
            return result
        placeholders = ','.join(['%s'] * len(listing_ids))
        for row in query(f"SELECT listing_id,skill_id FROM listing_skills WHERE listing_id IN ({placeholders})", tuple(listing_ids), all=True):
            result[row['listing_id']].add(row['skill_id'])
        return result

    @staticmethod
    def lock_owned_copy_source(cursor, listing_id, recruiter_id):
        """The fields a duplicate copies (FR-24), locked until commit; None if not theirs."""
        cursor.execute("SELECT title,description,requirements,opportunity_type,location,work_mode,duration,deadline FROM job_listings WHERE listing_id=%s AND recruiter_id=%s FOR UPDATE", (listing_id, recruiter_id))
        return cursor.fetchone()

    @staticmethod
    def copy_skills(cursor, from_listing_id, to_listing_id):
        cursor.execute("INSERT INTO listing_skills (listing_id,skill_id) SELECT %s,skill_id FROM listing_skills WHERE listing_id=%s", (to_listing_id, from_listing_id))

    # ----- used inside JobListing.save()'s transaction -----
    @staticmethod
    def lock_owned(cursor, listing_id, recruiter_id):
        """(listing_id, status) of the recruiter's listing, locked until commit; None if not theirs."""
        cursor.execute("SELECT listing_id,status FROM job_listings WHERE listing_id=%s AND recruiter_id=%s FOR UPDATE", (listing_id, recruiter_id))
        return cursor.fetchone()

    @staticmethod
    def update(cursor, listing_id, recruiter_id, data, status):
        cursor.execute("UPDATE job_listings SET title=%s,description=%s,requirements=%s,opportunity_type=%s,location=%s,work_mode=%s,duration=%s,deadline=%s,status=%s WHERE listing_id=%s AND recruiter_id=%s", (*data, status, listing_id, recruiter_id))

    @staticmethod
    def insert_draft(cursor, recruiter_id, data):
        cursor.execute("INSERT INTO job_listings (recruiter_id,title,description,requirements,opportunity_type,location,work_mode,duration,deadline,status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'Draft')", (recruiter_id, *data))
        return cursor.lastrowid

    @staticmethod
    def publish_new(cursor, listing_id):
        cursor.execute("UPDATE job_listings SET status='Published',published_at=NOW() WHERE listing_id=%s", (listing_id,))

    @staticmethod
    def keep_first_published_at(cursor, listing_id):
        cursor.execute("UPDATE job_listings SET published_at=COALESCE(published_at,NOW()) WHERE listing_id=%s", (listing_id,))

    @staticmethod
    def clear_skills(cursor, listing_id):
        cursor.execute("DELETE FROM listing_skills WHERE listing_id=%s", (listing_id,))

    @staticmethod
    def add_skills(cursor, listing_id, skill_ids):
        for sid in skill_ids: cursor.execute("INSERT IGNORE INTO listing_skills (listing_id,skill_id) VALUES (%s,%s)", (listing_id, sid))
