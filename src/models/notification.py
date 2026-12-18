from src.repositories.notification_repository import NotificationRepository


class Notification:
    @staticmethod
    def all(user_id): return NotificationRepository.for_user(user_id)

    @staticmethod
    def mark_read(notification_id, user_id):
        """A user can mark only their own notifications (the repository filters by user)."""
        NotificationRepository.mark_read(notification_id, user_id)
