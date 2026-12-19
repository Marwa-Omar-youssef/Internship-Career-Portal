from datetime import date, timedelta

from src.repositories.favorite_repository import FavoriteRepository

REMINDER_DAYS = 7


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

    @staticmethod
    def closing_soon(favorites, today=None, days=REMINDER_DAYS):
        """FR-23 (SRS v2.0): saved, still-published listings whose deadline is within
        `days` days (today included) and that the Student has not applied to yet,
        soonest deadline first."""
        today = today or date.today()
        last_day = today + timedelta(days=days)

        def deadline_of(item):
            value = item.get('deadline')
            return date.fromisoformat(value[:10]) if isinstance(value, str) else value

        due = [f for f in favorites or ()
               if f.get('listing_status') == 'Published' and not f.get('applied')
               and deadline_of(f) is not None and today <= deadline_of(f) <= last_day]
        return sorted(due, key=deadline_of)
