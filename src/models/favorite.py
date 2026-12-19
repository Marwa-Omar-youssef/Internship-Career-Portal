from src.repositories.favorite_repository import FavoriteRepository


class Favorite:
    @staticmethod
    def all(student_id): return FavoriteRepository.for_student(student_id)

    @staticmethod
    def toggle(student_id, listing_id):
        """Save or remove a favorite (FR-15). Returns True when saved, False when removed.

        Only listings a Student can find (published, deadline not passed) can be saved;
        a saved listing can always be removed, even after it closes or expires.
        """
        existing = FavoriteRepository.find(student_id, listing_id)
        if existing:
            FavoriteRepository.delete(existing['favorite_id'])
            return False
        if not FavoriteRepository.insert_if_open(student_id, listing_id):
            raise ValueError('Only open, published opportunities can be saved.')
        return True
