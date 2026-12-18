from src.repositories.skill_repository import SkillRepository


class Skill:
    @staticmethod
    def all(): return SkillRepository.all()
