from src.core.db_singleton import query, execute, Database
from src.core.business_rules import can_change_listing_status

class JobListing:
    @staticmethod
    def search(filters=None, student_id=None):
        f=filters or {}; where=["j.status='Published'", "j.deadline >= CURDATE()"]; args=[]
        for key,col in [('q',None),('type','j.opportunity_type'),('location','j.location'),('work_mode','j.work_mode')]:
            val=f.get(key)
            if val:
                if key=='q':
                    where.append("(j.title LIKE %s OR j.description LIKE %s OR j.requirements LIKE %s OR r.company_name LIKE %s OR EXISTS (SELECT 1 FROM listing_skills ls JOIN skills sk USING(skill_id) WHERE ls.listing_id=j.listing_id AND sk.skill_name LIKE %s))")
                    args += [f'%{val}%']*5
                else: where.append(f"{col}=%s"); args.append(val)
        order={'deadline':'j.deadline ASC','oldest':'j.published_at ASC'}.get(f.get('sort'),'j.published_at DESC')
        sql="SELECT j.*,r.company_name,(SELECT COUNT(*) FROM listing_skills WHERE listing_id=j.listing_id) skill_count" + (",EXISTS(SELECT 1 FROM favorites f WHERE f.listing_id=j.listing_id AND f.student_id=%s) is_favorite" if student_id else "") + " FROM job_listings j JOIN recruiters r USING(recruiter_id) WHERE " + " AND ".join(where) + " ORDER BY " + order
        if student_id: args=[student_id]+args
        return query(sql,tuple(args),all=True)

    @staticmethod
    def get(listing_id):
        return query("SELECT j.*,r.company_name,r.industry,r.description company_description,r.contact_information FROM job_listings j JOIN recruiters r USING(recruiter_id) WHERE j.listing_id=%s",(listing_id,),one=True)

    @staticmethod
    def skills(listing_id):
        return query("SELECT s.skill_id,s.skill_name FROM skills s JOIN listing_skills ls USING(skill_id) WHERE ls.listing_id=%s ORDER BY s.skill_name",(listing_id,),all=True)

    @staticmethod
    def save(recruiter_id, data, skill_ids, listing_id=None, status='Draft'):
        conn=Database.get_connection(); cur=conn.cursor()
        try:
            if listing_id:
                cur.execute("SELECT listing_id,status FROM job_listings WHERE listing_id=%s AND recruiter_id=%s FOR UPDATE",(listing_id,recruiter_id))
                current=cur.fetchone()
                if not current: raise ValueError('Listing not found or not owned by you.')
                if current[1]=='Closed': raise ValueError('Closed listings cannot be edited or published again.')
                if not can_change_listing_status(current[1],status): raise ValueError('Published listings cannot be moved back to Draft. Save your changes as published, or close the listing.')
                cur.execute("UPDATE job_listings SET title=%s,description=%s,requirements=%s,opportunity_type=%s,location=%s,work_mode=%s,duration=%s,deadline=%s,status=%s WHERE listing_id=%s AND recruiter_id=%s",(*data,status,listing_id,recruiter_id))
                lid=listing_id
                cur.execute("DELETE FROM listing_skills WHERE listing_id=%s",(lid,))
            else:
                cur.execute("INSERT INTO job_listings (recruiter_id,title,description,requirements,opportunity_type,location,work_mode,duration,deadline,status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'Draft')",(recruiter_id,*data))
                lid=cur.lastrowid
                if status=='Published': cur.execute("UPDATE job_listings SET status='Published',published_at=NOW() WHERE listing_id=%s",(lid,))
            for sid in skill_ids: cur.execute("INSERT IGNORE INTO listing_skills (listing_id,skill_id) VALUES (%s,%s)",(lid,sid))
            if listing_id and status=='Published': cur.execute("UPDATE job_listings SET published_at=COALESCE(published_at,NOW()) WHERE listing_id=%s",(lid,))
            conn.commit(); return lid
        except Exception: conn.rollback(); raise
        finally: cur.close(); conn.close()

    @staticmethod
    def owned(listing_id,recruiter_id): return query("SELECT * FROM job_listings WHERE listing_id=%s AND recruiter_id=%s",(listing_id,recruiter_id),one=True)
    @staticmethod
    def close(listing_id,recruiter_id):
        """Close a recruiter's own listing (FR-05); returns True when a row was changed."""
        return execute("UPDATE job_listings SET status='Closed' WHERE listing_id=%s AND recruiter_id=%s AND status<>'Closed'",(listing_id,recruiter_id))[1]>0
    @staticmethod
    def owned_all(recruiter_id): return query("SELECT * FROM job_listings WHERE recruiter_id=%s ORDER BY listing_id DESC",(recruiter_id,),all=True)
