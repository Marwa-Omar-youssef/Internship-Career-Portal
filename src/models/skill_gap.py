class SkillGap:
    """FR-16 rule: compare a Student's skills with a listing's required skills."""

    @staticmethod
    def compare(required, owned):
        """Returns matching and missing required skills and the match percentage.

        The percentage is None when the listing has no required skills, so no
        misleading 0% or 100% is shown.
        """
        mine = {skill['skill_id'] for skill in owned}
        matching = [skill for skill in required if skill['skill_id'] in mine]
        missing = [skill for skill in required if skill['skill_id'] not in mine]
        percent = round(len(matching) * 100 / len(required)) if required else None
        return {'matching': matching, 'missing': missing, 'percent': percent, 'has_skills': bool(owned)}
