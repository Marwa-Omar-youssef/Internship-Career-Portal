from src.core.db_singleton import query, execute


class NotificationRepository:
    @staticmethod
    def for_user(user_id):
        return query("SELECT * FROM notifications WHERE user_id=%s ORDER BY created_at DESC", (user_id,), all=True)

    @staticmethod
    def mark_read(notification_id, user_id):
        execute("UPDATE notifications SET is_read=TRUE WHERE notification_id=%s AND user_id=%s", (notification_id, user_id))

    @staticmethod
    def mark_all_read(user_id):
        """Returns how many notifications changed (FR-22)."""
        return execute("UPDATE notifications SET is_read=TRUE WHERE user_id=%s AND is_read=FALSE", (user_id,))[1]

    # The add_* methods run inside the caller's transaction (cursor), so a
    # notification is saved only if the change it reports is saved too.
    @staticmethod
    def add_for_student(cursor, student_id, message):
        cursor.execute("INSERT INTO notifications (user_id,message) SELECT user_id,%s FROM students WHERE student_id=%s", (message, student_id))

    @staticmethod
    def add_for_recruiter(cursor, recruiter_id, message):
        cursor.execute("INSERT INTO notifications (user_id,message) SELECT user_id,%s FROM recruiters WHERE recruiter_id=%s", (message, recruiter_id))

    @staticmethod
    def add_for_user(cursor, user_id, message):
        cursor.execute("INSERT INTO notifications (user_id,message) VALUES (%s,%s)", (user_id, message))
