import io
from datetime import date, timedelta
from unittest.mock import MagicMock, patch
import pytest
from werkzeug.datastructures import FileStorage
from src.models.resume import Resume
from src.models.application import Application
from src.models.job_listing import JobListing


def pdf(name, content):
    return FileStorage(stream=io.BytesIO(content), filename=name)


# ---------- FR-09: PDF validation ----------
def test_valid_pdf():
    assert Resume.validate_pdf(pdf("cv.pdf", b"%PDF-1.4 data"))[0]

def test_wrong_extension_rejected():
    ok, err = Resume.validate_pdf(pdf("cv.docx", b"%PDF-1.4"))
    assert not ok and "PDF" in err

def test_fake_pdf_rejected():
    assert not Resume.validate_pdf(pdf("cv.pdf", b"hello"))[0]

def test_empty_file_rejected():
    assert not Resume.validate_pdf(pdf("cv.pdf", b""))[0]

def test_over_5mb_rejected():
    ok, err = Resume.validate_pdf(pdf("cv.pdf", b"%PDF-" + b"0" * (5 * 1024 * 1024)))
    assert not ok and "5 MB" in err


# ---------- FR-06 / FR-07: search, filter, sort ----------
@patch("src.repositories.job_listing_repository.query")
def test_search_keyword(mock_q):
    JobListing.search({"q": "python"})
    sql, args = mock_q.call_args[0][0], mock_q.call_args[0][1]
    assert "LIKE" in sql and args == ("%python%",) * 5
    assert "j.status='Published'" in sql

@patch("src.repositories.job_listing_repository.query")
def test_filters(mock_q):
    JobListing.search({"type": "Internship", "location": "Cairo", "work_mode": "Remote"})
    sql, args = mock_q.call_args[0][0], mock_q.call_args[0][1]
    assert "j.opportunity_type=%s" in sql and "j.work_mode=%s" in sql
    assert args == ("Internship", "Cairo", "Remote")

@patch("src.repositories.job_listing_repository.query")
def test_sort_by_deadline_and_default(mock_q):
    JobListing.search({"sort": "deadline"})
    assert "ORDER BY j.deadline ASC" in mock_q.call_args[0][0]
    JobListing.search({})
    assert "ORDER BY j.published_at DESC" in mock_q.call_args[0][0]


# ---------- FR-08: deadline + duplicates ----------
def test_deadline_passed():
    assert Application.deadline_passed(date.today() - timedelta(days=1))
    assert not Application.deadline_passed(date.today())
    assert not Application.deadline_passed(date.today() + timedelta(days=3))

def fake_connection(fetch_results):
    conn, cur = MagicMock(), MagicMock()
    conn.cursor.return_value = cur
    cur.fetchone.side_effect = fetch_results
    return conn

def test_expired_listing_rejected():
    with patch("src.core.db_singleton.Database.get_connection", return_value=fake_connection([None])):
        with pytest.raises(ValueError, match="expired"):
            Application.submit(1, 1, 1)

def test_duplicate_application_rejected():
    with patch("src.core.db_singleton.Database.get_connection", return_value=fake_connection([(5,), (1,)])):
        with pytest.raises(ValueError, match="already applied"):
            Application.submit(1, 1, 1)