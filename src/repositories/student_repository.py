from src.core.db_singleton import Database, query, execute


class StudentRepository:
    @staticmethod
    def find_by_user(user_id):
        return query("SELECT * FROM students WHERE user_id=%s", (user_id,), one=True)

    @staticmethod
    def insert(user_id):
        return execute("INSERT INTO students (user_id) VALUES (%s)", (user_id,))[0]

    @staticmethod
    def update(student_id, fields, skill_ids, cursor=None):
        if cursor is None:
            with Database.transaction() as transaction_cursor:
                StudentRepository.update(student_id, fields, skill_ids, transaction_cursor)
            return

        cursor.execute(
            "UPDATE students SET university=%s,major=%s,graduation_year=%s,career_interests=%s WHERE student_id=%s",
            (fields['university'], fields['major'], fields['graduation_year'] or None,
             fields['career_interests'], student_id),
        )
        cursor.execute("DELETE FROM student_skills WHERE student_id=%s", (student_id,))
        for skill_id in skill_ids:
            cursor.execute(
                "INSERT IGNORE INTO student_skills (student_id,skill_id) VALUES (%s,%s)",
                (student_id, skill_id),
            )

    @staticmethod
    def skills(student_id):
        return query("SELECT s.skill_id,s.skill_name FROM skills s JOIN student_skills ss USING(skill_id) WHERE ss.student_id=%s ORDER BY s.skill_name", (student_id,), all=True)

    @staticmethod
    def resumes(student_id):
        return query("SELECT * FROM resumes WHERE student_id=%s ORDER BY uploaded_at DESC", (student_id,), all=True)

    @staticmethod
    def add_resume(student_id, filename, path):
        return execute("INSERT INTO resumes (student_id,file_name,file_path) VALUES (%s,%s,%s)", (student_id, filename, path))[0]
