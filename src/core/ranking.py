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


RANKING_STRATEGIES = {strategy.name: strategy for strategy in (NewestFirst(), DeadlineFirst(), OldestFirst())}
DEFAULT_RANKING = 'newest'


def ranking_for(name):
    """The strategy for a Sort value; unknown values fall back to newest first."""
    return RANKING_STRATEGIES.get(name) or RANKING_STRATEGIES[DEFAULT_RANKING]
