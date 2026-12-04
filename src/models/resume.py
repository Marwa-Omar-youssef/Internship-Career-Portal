from src.core.db_singleton import query
class Resume:
    @staticmethod
    def by_id(resume_id): return query("SELECT * FROM resumes WHERE resume_id=%s",(resume_id,),one=True)
