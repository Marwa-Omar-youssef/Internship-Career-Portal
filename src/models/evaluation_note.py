from src.repositories.evaluation_note_repository import EvaluationNoteRepository


class EvaluationNote:
    @staticmethod
    def add(application_id, recruiter_id, content):
        """Private note (FR-19); saved only for an application on the recruiter's own listing."""
        return EvaluationNoteRepository.add_if_owned(application_id, recruiter_id, content)

    @staticmethod
    def for_application(application_id, recruiter_id):
        return EvaluationNoteRepository.for_application(application_id, recruiter_id)
