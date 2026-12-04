from src.core.db_singleton import query,execute
class Notification:
    @staticmethod
    def all(user_id): return query("SELECT * FROM notifications WHERE user_id=%s ORDER BY created_at DESC",(user_id,),all=True)
    @staticmethod
    def mark_read(notification_id,user_id): execute("UPDATE notifications SET is_read=TRUE WHERE notification_id=%s AND user_id=%s",(notification_id,user_id))
