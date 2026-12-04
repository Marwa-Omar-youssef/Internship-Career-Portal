from src.core.db_singleton import query, execute
class Recruiter:
    @staticmethod
    def by_user(user_id): return query("SELECT * FROM recruiters WHERE user_id=%s", (user_id,), one=True)
    @staticmethod
    def create(user_id, company): return execute("INSERT INTO recruiters (user_id,company_name) VALUES (%s,%s)",(user_id,company))[0]
    @staticmethod
    def update(recruiter_id, data):
        execute("UPDATE recruiters SET company_name=%s,industry=%s,description=%s,contact_information=%s WHERE recruiter_id=%s",(data['company_name'],data['industry'],data['description'],data['contact_information'],recruiter_id))
