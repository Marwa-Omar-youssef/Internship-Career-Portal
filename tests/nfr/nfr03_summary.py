"""Summarise the NFR-03 usability sessions from docs/nfr/nfr03_results.csv.

    python tests/nfr/nfr03_summary.py [path/to/nfr03_results.csv]

It only reads what the team recorded (docs/nfr/nfr03_usability_protocol.md, section 7)
and prints, per group (S = students, R = recruiters), the number of unaided successes,
the verdict against SRS NFR-03 (at least 4 of 5 first-time users), and the optional
figures (median time, mean ratings, confusing moments).

Rules, from the SRS and the protocol:
- a row whose `completed` cell is still empty is a session not yet run and is not counted;
- a row with `first_time_user` other than yes is not counted (NFR-03 needs first-time users);
- a success is completed=yes, assisted=no and, if a time is given, at most 600 seconds;
- MET needs five counted participants in the group and at least four successes.
It never invents rows. It exits with 0 only when both groups are MET, 1 when the
sample is incomplete or a group is not met, and 2 when the file has errors (a repeated
participant code, a code in the wrong group, or an unreadable value).
"""
import csv
import statistics
import sys
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[2] / 'docs' / 'nfr' / 'nfr03_results.csv'
GROUPS = {'S': 'Students (search and apply)', 'R': 'Recruiters (create and publish a listing)'}
RATINGS = ('q1_easy', 'q2_knew_next_step', 'q3_clear_labels', 'q4_confident')
REQUIRED_PER_GROUP = 5
PASSES_NEEDED = 4
TIME_LIMIT_SECONDS = 600
YES, NO = ('yes', 'y', 'true', '1'), ('no', 'n', 'false', '0')


def cell(row, key):
    return str(row.get(key) or '').strip()


def yes(value):
    return str(value).strip().lower() in YES


def check(rows):
    """Return a list of problems that make the file unreliable."""
    problems, seen = [], set()
    for number, r in enumerate(rows, start=2):          # line 1 is the header
        code, group = cell(r, 'participant').upper(), cell(r, 'group').upper()[:1]
        if not cell(r, 'completed'):
            continue
        if code in seen:
            problems.append(f'line {number}: participant {code} appears twice')
        seen.add(code)
        if group not in GROUPS or not code.startswith(group):
            problems.append(f'line {number}: participant {code} is not in its group ({cell(r, "group")})')
        for key in ('first_time_user', 'completed', 'assisted'):
            if cell(r, key).lower() not in YES + NO:
                problems.append(f'line {number}: {key} must be yes or no, not "{cell(r, key)}"')
        for key in ('time_seconds',) + RATINGS:
            value = cell(r, key)
            if value:
                try:
                    number_value = float(value)
                except ValueError:
                    problems.append(f'line {number}: {key} is not a number: "{value}"')
                    continue
                if key in RATINGS and not 1 <= number_value <= 5:
                    problems.append(f'line {number}: {key} must be 1-5, not {value}')
    return problems


def success(r):
    time = cell(r, 'time_seconds')
    in_time = not time or float(time) <= TIME_LIMIT_SECONDS
    return yes(cell(r, 'completed')) and not yes(cell(r, 'assisted')) and in_time


def summarise(rows):
    """Return {group: summary dict} for the rows of one results file."""
    result = {}
    for group in GROUPS:
        mine = [r for r in rows if cell(r, 'group').upper().startswith(group)]
        recorded = [r for r in mine if cell(r, 'completed')]
        counted = [r for r in recorded if yes(cell(r, 'first_time_user'))]
        passed = [r for r in counted if success(r)]
        times = [float(cell(r, 'time_seconds')) for r in passed if cell(r, 'time_seconds')]
        ratings = {}
        for q in RATINGS:
            values = [float(cell(r, q)) for r in counted if cell(r, q)]
            ratings[q] = round(statistics.mean(values), 1) if values else None
        result[group] = {
            'participants': len(counted),
            'not_yet_run': len(mine) - len(recorded),
            'excluded_not_first_time': len(recorded) - len(counted),
            'unaided_successes': len(passed),
            'complete_sample': len(counted) >= REQUIRED_PER_GROUP,
            'met': len(counted) >= REQUIRED_PER_GROUP and len(passed) >= PASSES_NEEDED,
            'median_time_seconds': statistics.median(times) if times else None,
            'mean_ratings': ratings,
            'confusing_moments': [cell(r, 'most_confusing_moment') for r in counted if cell(r, 'most_confusing_moment')],
        }
    return result


def main(path):
    path = Path(path)
    if not path.exists():
        print(f'No results yet: {path} does not exist. Run the sessions first (docs/nfr/nfr03_usability_protocol.md).')
        return 1
    with path.open(newline='', encoding='utf-8') as handle:
        rows = list(csv.DictReader(handle))
    problems = check(rows)
    if problems:
        print('The results file has errors; fix them before reporting:')
        for problem in problems:
            print(f'  - {problem}')
        return 2
    summary = summarise(rows)
    all_met = True
    for group, label in GROUPS.items():
        s = summary[group]
        all_met &= s['met']
        if s['met']:
            verdict = 'MET'
        elif s['complete_sample']:
            verdict = 'NOT MET'
        else:
            verdict = f'INCOMPLETE ({s["participants"]} of {REQUIRED_PER_GROUP} first-time participants recorded)'
        print(f'{label}: {s["unaided_successes"]}/{s["participants"]} unaided successes -> {verdict}')
        if s['not_yet_run'] or s['excluded_not_first_time']:
            print(f'  not yet run: {s["not_yet_run"]}; not counted (not first-time): {s["excluded_not_first_time"]}')
        print(f'  median time of successful tasks: {s["median_time_seconds"]} s; mean ratings (1-5): {s["mean_ratings"]}')
        for moment in s['confusing_moments']:
            print(f'  - {moment}')
    return 0 if all_met else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else DEFAULT))
