"""The submitted PDFs must be readable. A text-mode copy once replaced the Design
Document's binary bytes with U+FFFD (EF BF BD) and the broken file reached main."""
from pathlib import Path

import pytest
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS = [
    ROOT / 'docs' / 'CSAI203_SRS_Team_202401652.pdf',
    ROOT / 'docs' / 'CSAI203_Design_Team_202401652.pdf',
    ROOT / 'FinalReport.pdf',
]


@pytest.mark.parametrize('path', DOCUMENTS, ids=lambda p: p.name)
def test_submitted_pdf_is_intact_and_readable(path):
    data = path.read_bytes()
    assert data.startswith(b'%PDF-')
    assert b'\xef\xbf\xbd' not in data, 'binary bytes were replaced by U+FFFD'
    reader = PdfReader(path, strict=True)
    assert len(reader.pages) > 0
    assert len(reader.pages[0].extract_text().strip()) > 50
