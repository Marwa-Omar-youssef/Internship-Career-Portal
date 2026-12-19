"""Bonus 1D: Singleton, Adapter and Strategy patterns."""
from datetime import date
from io import BytesIO

from pypdf import PdfWriter

from src.core import db_singleton
from src.core.pdf_adapter import PdfInspector, PypdfAdapter, pdf_inspector
from src.core.ranking import (
    RANKING_STRATEGIES, DeadlineFirst, NewestFirst, OldestFirst, RankingStrategy, ranking_for,
)
from src.models.job_listing import JobListing
from src.models.resume import Resume
from src.models.skill_gap import SkillGap
from src.repositories.job_listing_repository import JobListingRepository


def pdf_bytes(pages=1):
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=200, height=200)
    out = BytesIO(); writer.write(out); out.seek(0)
    return out


# ----- Singleton: one shared connection pool per database target -----

def test_database_is_a_singleton_with_one_pool_per_settings(monkeypatch):
    created = []

    class FakePool:
        def __init__(self, **kwargs):
            created.append(kwargs)

    monkeypatch.setattr(db_singleton.Database, '_pools', {})
    monkeypatch.setattr(db_singleton.pooling, 'MySQLConnectionPool', FakePool)

    first = db_singleton.Database.initialize()
    second = db_singleton.Database.initialize()

    assert first is second
    assert len(created) == 1


# ----- Adapter: pypdf behind the PdfInspector interface -----

def test_the_application_uses_the_adapter_interface():
    assert isinstance(pdf_inspector, PdfInspector)
    assert isinstance(pdf_inspector, PypdfAdapter)


def test_adapter_accepts_a_real_pdf_and_counts_its_pages():
    assert pdf_inspector.is_readable(pdf_bytes()) is True
    assert pdf_inspector.page_count(pdf_bytes(pages=3)) == 3


def test_adapter_rejects_broken_files_without_raising():
    broken = BytesIO(b'%PDF-1.4 this is not really a PDF')
    assert pdf_inspector.is_readable(broken) is False
    assert pdf_inspector.page_count(broken) == 0
    assert broken.tell() == 0  # the upload can still be saved afterwards


def test_resume_model_depends_on_the_adapter_not_on_pypdf(monkeypatch):
    class AlwaysReadable(PdfInspector):
        def is_readable(self, stream):
            return True

    monkeypatch.setattr('src.models.resume.pdf_inspector', AlwaysReadable())
    assert Resume.is_readable_pdf(BytesIO(b'anything')) is True


# ----- Strategy: interchangeable opportunity rankings -----

LISTINGS = [
    {'listing_id': 1, 'published_at': '2026-12-01', 'deadline': date(2027, 1, 20)},
    {'listing_id': 2, 'published_at': '2026-12-10', 'deadline': date(2027, 1, 5)},
    {'listing_id': 3, 'published_at': '2026-11-20', 'deadline': date(2027, 2, 1)},
]


def ids(listings):
    return [listing['listing_id'] for listing in listings]


def test_each_sort_option_is_a_strategy_with_the_same_interface():
    assert set(RANKING_STRATEGIES) >= {'newest', 'deadline', 'oldest'}
    assert all(isinstance(s, RankingStrategy) for s in RANKING_STRATEGIES.values())


def test_strategies_order_the_same_listings_differently():
    assert ids(NewestFirst().rank(LISTINGS)) == [2, 1, 3]
    assert ids(DeadlineFirst().rank(LISTINGS)) == [2, 1, 3]
    assert ids(OldestFirst().rank(LISTINGS)) == [3, 1, 2]
    assert ids(LISTINGS) == [1, 2, 3]  # strategies return a new list


def test_deadline_strategy_puts_the_soonest_deadline_first():
    listings = LISTINGS + [{'listing_id': 4, 'published_at': '2026-12-11', 'deadline': date(2027, 1, 1)}]
    assert ids(DeadlineFirst().rank(listings)) == [4, 2, 1, 3]


def test_unknown_sort_values_fall_back_to_newest_first():
    assert isinstance(ranking_for('drop table'), NewestFirst)
    assert isinstance(ranking_for(None), NewestFirst)


def test_search_applies_the_selected_strategy(monkeypatch):
    monkeypatch.setattr(JobListingRepository, 'search', staticmethod(lambda *_a: list(LISTINGS)))
    assert ids(JobListing.search({'sort': 'oldest'})) == [3, 1, 2]
    assert ids(JobListing.search({})) == [2, 1, 3]


# ----- FR-16 rule moved from the controller into a model -----

def test_skill_gap_lists_matching_and_missing_skills():
    required = [{'skill_id': 1, 'skill_name': 'Python'}, {'skill_id': 2, 'skill_name': 'SQL'}]
    gap = SkillGap.compare(required, [{'skill_id': 1, 'skill_name': 'Python'}])
    assert [s['skill_name'] for s in gap['matching']] == ['Python']
    assert [s['skill_name'] for s in gap['missing']] == ['SQL']
    assert gap['percent'] == 50 and gap['has_skills'] is True


def test_skill_gap_has_no_percentage_without_required_skills():
    assert SkillGap.compare([], [])['percent'] is None
