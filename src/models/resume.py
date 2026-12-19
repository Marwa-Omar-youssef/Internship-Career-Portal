import os
from pathlib import Path
from uuid import uuid4
from pypdf import PdfReader
from werkzeug.utils import secure_filename
from src.core.db_singleton import query

MAX_RESUME_SIZE = 5 * 1024 * 1024  # 5 MB
UNREADABLE_PDF_MESSAGE = 'The uploaded file is not a valid, readable PDF.'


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

        The same résumé can be attached to several applications for the same
        recruiter, so LIMIT 1 keeps the result to a single row.
        """
        return query(
            "SELECT r.* FROM resumes r JOIN applications a USING(resume_id) "
            "JOIN job_listings j USING(listing_id) "
            "WHERE r.resume_id=%s AND j.recruiter_id=%s LIMIT 1",
            (resume_id, recruiter_id), one=True,
        )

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
    def is_readable_pdf(stream):
        """True only for an unencrypted PDF that parses and has at least one page (FR-09)."""
        stream.seek(0)
        try:
            pdf = PdfReader(stream, strict=True)
            if pdf.is_encrypted or not pdf.pages:
                return False
            return pdf.trailer['/Root'].get('/Type') == '/Catalog'
        except Exception:
            return False
        finally:
            stream.seek(0)

    @staticmethod
    def check_upload(upload):
        """Full FR-09 validation used by every upload route: (ok, error_message)."""
        ok, error = Resume.validate_pdf(upload)
        if not ok:
            return ok, error
        if not Resume.is_readable_pdf(upload.stream):
            return False, UNREADABLE_PDF_MESSAGE
        return True, None

    @staticmethod
    def store(upload, folder):
        """Saves the file under a random name and returns (original_name, saved_path)."""
        directory = Path(folder); directory.mkdir(parents=True, exist_ok=True)
        original = secure_filename(upload.filename) or 'resume.pdf'
        path = directory / f'{uuid4().hex}.pdf'
        upload.save(path)
        return original, str(path)
