from src.repositories.notification_repository import NotificationRepository


class Notification:
    @staticmethod
    def all(user_id): return NotificationRepository.for_user(user_id)

    @staticmethod
    def mark_read(notification_id, user_id):
        """A user can mark only their own notifications (the repository filters by user)."""
        NotificationRepository.mark_read(notification_id, user_id)

    @staticmethod
    def unread_count(notifications):
        """FR-22: how many of the given notifications are unread."""
        return sum(1 for n in notifications or () if not n.get('is_read'))

    @staticmethod
    def mark_all_read(user_id):
        """FR-22: mark all of this user's notifications read; returns how many changed."""
        return NotificationRepository.mark_all_read(user_id)
