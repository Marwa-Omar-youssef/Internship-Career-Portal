"""Strategy pattern (Bonus 1D): interchangeable rules for ordering opportunities.

Each strategy ranks the listings a search returned. The Student picks one with
the Sort menu; JobListing.search() looks it up by name and applies it, without
knowing how it ranks. A new ordering is a new class added to RANKING_STRATEGIES;
no controller, model or SQL changes.
"""
from datetime import date, datetime


def _as_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str) and value:
        return date.fromisoformat(value[:10])
    return None


class RankingStrategy:
    """Common interface: rank(listings, context) returns a new, ordered list."""
    name = ''
    label = ''

    def rank(self, listings, context=None):
        raise NotImplementedError


class _ByField(RankingStrategy):
    field, newest_first = '', False

    def rank(self, listings, context=None):
        # Missing values go last whatever the direction; sorted() is stable.
        present = [l for l in listings if l.get(self.field) is not None]
        missing = [l for l in listings if l.get(self.field) is None]
        present.sort(key=lambda l: _as_date(l[self.field]) if 'deadline' in self.field
                     else l[self.field], reverse=self.newest_first)
        return present + missing


class NewestFirst(_ByField):
    name, label, field, newest_first = 'newest', 'Newest', 'published_at', True


class DeadlineFirst(_ByField):
    name, label, field = 'deadline', 'Deadline', 'deadline'


class OldestFirst(_ByField):
    name, label, field = 'oldest', 'Oldest', 'published_at'


class BestSkillMatch(RankingStrategy):
    """FR-21 (SRS v2.0): highest share of required skills the Student has first.

    A rule-based ordering (the FR-16 percentage), not an AI recommendation.
    context: {'student_skill_ids': set, 'listing_skill_ids': {listing_id: set}}.
    Each returned listing is a copy with 'match_percent' added (None when the
    listing requires no skills; such listings come last). Ties: soonest deadline.
    """
    name, label = 'match', 'Best skill match'

    @staticmethod
    def percent(student_skill_ids, required):
        return round(len(required & student_skill_ids) * 100 / len(required)) if required else None

    def rank(self, listings, context=None):
        context = context or {}
        mine = set(context.get('student_skill_ids') or ())
        required_by_listing = context.get('listing_skill_ids') or {}
        scored = [dict(listing, match_percent=self.percent(mine, set(required_by_listing.get(listing.get('listing_id'), ()))))
                  for listing in listings]
        scored = DeadlineFirst().rank(scored)  # tie-break, kept by the stable sort below
        return sorted(scored, key=lambda l: (l['match_percent'] is None, -(l['match_percent'] or 0)))


RANKING_STRATEGIES = {strategy.name: strategy for strategy in (NewestFirst(), DeadlineFirst(), OldestFirst(), BestSkillMatch())}
DEFAULT_RANKING = 'newest'


def ranking_for(name):
    """The strategy for a Sort value; unknown values fall back to newest first."""
    return RANKING_STRATEGIES.get(name) or RANKING_STRATEGIES[DEFAULT_RANKING]
