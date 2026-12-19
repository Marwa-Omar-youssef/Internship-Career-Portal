from src.core.db_singleton import query


class SkillRepository:
    @staticmethod
    def all():
        return query("SELECT skill_id,skill_name FROM skills ORDER BY skill_name", all=True)
