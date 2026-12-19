"""Summarise the NFR-03 usability sessions from docs/nfr/nfr03_results.csv.

    python tests/nfr/nfr03_summary.py [path/to/nfr03_results.csv]

It only reads what the team recorded (see docs/nfr/nfr03_usability_protocol.md, section 7)
and prints the figures the Final Report needs in section 2.3: per group (S = students,
R = recruiters) the number of unaided successes out of the participants, the pass verdict
(at least 4 of 5), the median time and the mean of each rating. It never invents rows: with
no results file, or fewer than five participants in a group, it says so and exits with 1.
"""
import csv
import statistics
import sys
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[2] / 'docs' / 'nfr' / 'nfr03_results.csv'
GROUPS = {'S': 'Students (apply to an opportunity)', 'R': 'Recruiters (publish a listing)'}
RATINGS = ('q1_easy', 'q2_knew_next_step', 'q3_clear_labels', 'q4_confident')
REQUIRED_PER_GROUP = 5
PASSES_NEEDED = 4


def yes(value):
    return str(value).strip().lower() in ('yes', 'y', 'true', '1')


def summarise(rows):
    """Return {group: summary dict} for the rows of one results file."""
    result = {}
    for group in GROUPS:
        mine = [r for r in rows if str(r.get('group', '')).strip().upper().startswith(group)]
        passed = [r for r in mine if yes(r.get('completed')) and not yes(r.get('assisted'))]
        times = [float(r['time_seconds']) for r in passed if str(r.get('time_seconds', '')).strip()]
        ratings = {}
        for q in RATINGS:
            values = [float(r[q]) for r in mine if str(r.get(q, '')).strip()]
            ratings[q] = round(statistics.mean(values), 1) if values else None
        result[group] = {
            'participants': len(mine),
            'unaided_successes': len(passed),
            'complete_sample': len(mine) >= REQUIRED_PER_GROUP,
            'met': len(mine) >= REQUIRED_PER_GROUP and len(passed) >= PASSES_NEEDED,
            'median_time_seconds': statistics.median(times) if times else None,
            'mean_ratings': ratings,
            'confusing_moments': [r['most_confusing_moment'].strip() for r in mine
                                  if str(r.get('most_confusing_moment', '')).strip()],
        }
    return result


def main(path):
    path = Path(path)
    if not path.exists():
        print(f'No results yet: {path} does not exist. Run the sessions first (docs/nfr/nfr03_usability_protocol.md).')
        return 1
    with path.open(newline='', encoding='utf-8') as handle:
        summary = summarise(list(csv.DictReader(handle)))
    complete = True
    for group, label in GROUPS.items():
        s = summary[group]
        complete &= s['complete_sample']
        verdict = 'MET' if s['met'] else ('NOT MET' if s['complete_sample'] else 'INCOMPLETE (fewer than 5 participants)')
        print(f'{label}: {s["unaided_successes"]}/{s["participants"]} unaided successes -> {verdict}')
        print(f'  median time of successful tasks: {s["median_time_seconds"]} s; mean ratings (1-5): {s["mean_ratings"]}')
        for moment in s['confusing_moments']:
            print(f'  - {moment}')
    return 0 if complete else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else DEFAULT))
