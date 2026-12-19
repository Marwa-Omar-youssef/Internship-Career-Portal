import os

from pypdf import PdfReader

from src.repositories.resume_repository import ResumeFileRepository, ResumeRepository

MAX_RESUME_SIZE = 5 * 1024 * 1024  # 5 MB
UNREADABLE_PDF_MESSAGE = 'The uploaded file is not a valid, readable PDF.'


class Resume:
    @staticmethod
    def by_id(resume_id): return ResumeRepository.find(resume_id)

    @staticmethod
    def for_recruiter(resume_id, recruiter_id):
        """Return a résumé only if it was submitted to one of this recruiter's listings."""
        return ResumeRepository.find_for_recruiter(resume_id, recruiter_id)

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
        return ResumeFileRepository.save(upload, folder)

    @staticmethod
    def discard(path):
        """Delete a stored file whose database row could not be saved."""
        ResumeFileRepository.delete(path)

    @staticmethod
    def file_path(stored_path, upload_folder, base_dir):
        """The résumé file to send, or None if it is missing or outside the upload folder."""
        return ResumeFileRepository.resolve(stored_path, upload_folder, base_dir)
