import csv
from io import StringIO

# Columns a recruiter may export (FR-25). Private notes and résumé paths are never exported.
EXPORT_COLUMNS = (
    ('Name', 'student_name'),
    ('Email', 'student_email'),
    ('University', 'university'),
    ('Major', 'major'),
    ('Status', 'status'),
    ('Review group', 'review_group'),
    ('Submitted at', 'submitted_at'),
)
_FORMULA_START = ('=', '+', '-', '@', '\t', '\r')


class ApplicantExport:
    """FR-25 (SRS v2.0): a listing's applicants as CSV text."""

    @staticmethod
    def safe_cell(value):
        """Spreadsheet-safe text: a leading = + - @ would run as a formula, so prefix it with '."""
        text = '' if value is None else str(value)
        return "'" + text if text.startswith(_FORMULA_START) else text

    @staticmethod
    def to_csv(applications):
        out = StringIO()
        writer = csv.writer(out)
        writer.writerow([header for header, _ in EXPORT_COLUMNS])
        for application in applications or ():
            writer.writerow([ApplicantExport.safe_cell(application.get(key)) for _, key in EXPORT_COLUMNS])
        return out.getvalue()

    @staticmethod
    def file_name(listing_id):
        return f'applicants-listing-{listing_id}.csv'
