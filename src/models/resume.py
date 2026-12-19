import os
from pathlib import Path
from uuid import uuid4
from werkzeug.utils import secure_filename
from src.core.db_singleton import query

MAX_RESUME_SIZE = 5 * 1024 * 1024  # 5 MB


class Resume:
    @staticmethod
    def by_id(resume_id): return query("SELECT * FROM resumes WHERE resume_id=%s",(resume_id,),one=True)

    @staticmethod
    def validate_pdf(upload):
        """Returns (ok, error_message): extension, real %PDF- header, not empty, max 5 MB."""
        if upload is None or not upload.filename:
            return False, 'No file selected.'
        if not upload.filename.lower().endswith('.pdf'):
            return False, 'Résumé must be a PDF file.'
        upload.stream.seek(0, os.SEEK_END); size = upload.stream.tell(); upload.stream.seek(0)
        header = upload.stream.read(5); upload.stream.seek(0)
        if size == 0: return False, 'Résumé file is empty.'
        if size > MAX_RESUME_SIZE: return False, 'Résumé must be 5 MB or smaller.'
        if header != b'%PDF-': return False, 'The uploaded file is not a valid PDF.'
        return True, None

    @staticmethod
    def store(upload, folder):
        """Saves the file under a random name and returns (original_name, saved_path)."""
        directory = Path(folder); directory.mkdir(parents=True, exist_ok=True)
        original = secure_filename(upload.filename) or 'resume.pdf'
        path = directory / f'{uuid4().hex}.pdf'
        upload.save(path)
        return original, str(path)
