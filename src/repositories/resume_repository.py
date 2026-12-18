from pathlib import Path
from uuid import uuid4

from werkzeug.utils import secure_filename

from src.core.db_singleton import query


class ResumeRepository:
    """Résumé rows in the resumes table."""

    @staticmethod
    def find(resume_id):
        return query("SELECT * FROM resumes WHERE resume_id=%s", (resume_id,), one=True)

    @staticmethod
    def find_for_recruiter(resume_id, recruiter_id):
        """The résumé only if it was submitted to one of this recruiter's listings.

        The same résumé can be attached to several applications for the same
        recruiter, so LIMIT 1 keeps the result to a single row.
        """
        return query(
            "SELECT r.* FROM resumes r JOIN applications a USING(resume_id) "
            "JOIN job_listings j USING(listing_id) "
            "WHERE r.resume_id=%s AND j.recruiter_id=%s LIMIT 1",
            (resume_id, recruiter_id), one=True,
        )


class ResumeFileRepository:
    """Résumé PDF files on disk (file I/O kept out of models and controllers)."""

    @staticmethod
    def save(upload, folder):
        """Save under a random name; returns (safe original name, saved path)."""
        directory = Path(folder); directory.mkdir(parents=True, exist_ok=True)
        original = secure_filename(upload.filename) or 'resume.pdf'
        path = directory / f'{uuid4().hex}.pdf'
        upload.save(path)
        return original, str(path)

    @staticmethod
    def delete(path):
        if path:
            Path(path).unlink(missing_ok=True)

    @staticmethod
    def resolve(stored_path, upload_folder, base_dir):
        """The real file for a stored path, only if it lies inside the upload folder; else None.

        Accepts the older project-relative paths as well as absolute ones.
        """
        upload_root = Path(upload_folder).expanduser()
        if not upload_root.is_absolute():
            upload_root = Path(base_dir) / upload_root
        upload_root = upload_root.resolve()

        path = Path(stored_path).expanduser()
        candidates = [path] if path.is_absolute() else [Path(base_dir) / path, upload_root / path]
        for candidate in candidates:
            try:
                resolved = candidate.resolve(strict=True)
                resolved.relative_to(upload_root)
            except (OSError, ValueError):
                continue
            if resolved.is_file():
                return resolved
        return None
