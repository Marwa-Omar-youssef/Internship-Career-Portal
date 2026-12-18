from src.core.db_singleton import query


class InterviewRepository:
    @staticmethod
    def for_application(application_id):
        return query("SELECT * FROM interviews WHERE application_id=%s", (application_id,), one=True)

    @staticmethod
    def upsert(cursor, application_id, date_time, fmt, location):
        """One interview per application: insert it, or update the existing one."""
        cursor.execute("INSERT INTO interviews (application_id,date_time,format,location_or_link) VALUES (%s,%s,%s,%s) ON DUPLICATE KEY UPDATE date_time=VALUES(date_time),format=VALUES(format),location_or_link=VALUES(location_or_link)", (application_id, date_time, fmt, location))
