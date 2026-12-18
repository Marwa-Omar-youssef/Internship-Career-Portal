from src.core.business_rules import can_change_listing_status
from src.core.ranking import ranking_for
from src.repositories.base import Repository
from src.repositories.job_listing_repository import JobListingRepository


class JobListing:
    @staticmethod
    def search(filters=None, student_id=None, context=None):
        """Open listings matching the filters, ordered by the chosen ranking Strategy."""
        listings = JobListingRepository.search(filters, student_id)
        if listings is None:
            return listings
        return ranking_for((filters or {}).get('sort')).rank(list(listings), context)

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
