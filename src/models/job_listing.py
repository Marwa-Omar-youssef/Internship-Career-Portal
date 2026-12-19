from datetime import date

from src.core.business_rules import can_change_listing_status
from src.core.ranking import ranking_for
from src.repositories.base import Repository
from src.repositories.job_listing_repository import JobListingRepository
from src.repositories.student_repository import StudentRepository

MAX_TITLE_LENGTH = 150


class JobListing:
    @staticmethod
    def search(filters=None, student_id=None, context=None):
        """Open listings matching the filters, ordered by the chosen ranking Strategy."""
        listings = JobListingRepository.search(filters, student_id)
        if listings is None:
            return listings
        strategy = ranking_for((filters or {}).get('sort'))
        if strategy.name == 'match' and context is None:
            context = JobListing.match_context(student_id, [l['listing_id'] for l in listings])
        return strategy.rank(list(listings), context)

    @staticmethod
    def match_context(student_id, listing_ids):
        """Data the 'Best skill match' strategy needs (FR-21)."""
        mine = {s['skill_id'] for s in StudentRepository.skills(student_id)} if student_id else set()
        return {'student_skill_ids': mine, 'listing_skill_ids': JobListingRepository.skill_ids_for(listing_ids)}

    @staticmethod
    def copy_title(title):
        """'Copy of <title>', shortened so it fits the 150-character title column."""
        prefix = 'Copy of '
        return prefix + title[:MAX_TITLE_LENGTH - len(prefix)]

    @staticmethod
    def duplicate(listing_id, recruiter_id, today=None):
        """FR-24 (SRS v2.0): copy one of the recruiter's listings, with its skills, as a new Draft.

        Works for any status, so a closed listing can be posted again. A deadline
        that has passed becomes today, so the recruiter sets a new one before publishing.
        Returns the new listing id.
        """
        today = today or date.today()
        with Repository.transaction() as cur:
            source = JobListingRepository.lock_owned_copy_source(cur, listing_id, recruiter_id)
            if not source: raise ValueError('Listing not found or not owned by you.')
            title, description, requirements, optype, location, mode, duration, deadline = source
            if deadline is None or deadline < today:
                deadline = today
            new_id = JobListingRepository.insert_draft(
                cur, recruiter_id,
                (JobListing.copy_title(title), description, requirements, optype, location, mode, duration, deadline))
            JobListingRepository.copy_skills(cur, listing_id, new_id)
        return new_id

    @staticmethod
    def get(listing_id):
        return JobListingRepository.get(listing_id)

    @staticmethod
    def skills(listing_id):
        return JobListingRepository.skills(listing_id)

    @staticmethod
    def save(recruiter_id, data, skill_ids, listing_id=None, status='Draft'):
        """Create or edit a listing with its skills (FR-05) in one transaction; returns its id."""
        with Repository.transaction() as cur:
            if listing_id:
                current = JobListingRepository.lock_owned(cur, listing_id, recruiter_id)
                if not current: raise ValueError('Listing not found or not owned by you.')
                if current[1] == 'Closed': raise ValueError('Closed listings cannot be edited or published again.')
                if not can_change_listing_status(current[1], status): raise ValueError('Published listings cannot be moved back to Draft. Save your changes as published, or close the listing.')
                JobListingRepository.update(cur, listing_id, recruiter_id, data, status)
                lid = listing_id
                JobListingRepository.clear_skills(cur, lid)
            else:
                lid = JobListingRepository.insert_draft(cur, recruiter_id, data)
                if status == 'Published': JobListingRepository.publish_new(cur, lid)
            JobListingRepository.add_skills(cur, lid, skill_ids)
            if listing_id and status == 'Published': JobListingRepository.keep_first_published_at(cur, lid)
        return lid

    @staticmethod
    def owned(listing_id, recruiter_id): return JobListingRepository.owned(listing_id, recruiter_id)

    @staticmethod
    def close(listing_id, recruiter_id):
        """Close a recruiter's own listing (FR-05); returns True when a row was changed."""
        return JobListingRepository.close(listing_id, recruiter_id)

    @staticmethod
    def owned_all(recruiter_id): return JobListingRepository.owned_all(recruiter_id)
