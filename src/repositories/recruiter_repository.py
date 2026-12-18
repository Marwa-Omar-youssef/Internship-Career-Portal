from src.core.db_singleton import Database, query, execute


class RecruiterRepository:
    @staticmethod
    def find_by_user(user_id):
        return query("SELECT * FROM recruiters WHERE user_id=%s", (user_id,), one=True)

    @staticmethod
    def insert(user_id, company, cursor=None):
        if cursor is None:
            return execute(
                "INSERT INTO recruiters (user_id,company_name) VALUES (%s,%s)",
                (user_id, company),
            )[0]
        cursor.execute(
            "INSERT INTO recruiters (user_id,company_name) VALUES (%s,%s)",
            (user_id, company),
        )
        return cursor.lastrowid

    @staticmethod
    def update(recruiter_id, data, cursor=None):
        if cursor is None:
            with Database.transaction() as transaction_cursor:
                RecruiterRepository.update(recruiter_id, data, transaction_cursor)
            return

        cursor.execute(
            "UPDATE recruiters SET company_name=%s,industry=%s,description=%s,contact_information=%s WHERE recruiter_id=%s",
            (data['company_name'], data['industry'], data['description'],
             data['contact_information'], recruiter_id),
        )
