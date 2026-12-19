"""Tests for the NFR-03 summary tool. The rows below are made-up test fixtures for the
calculation only; they are not usability results and are never written to docs/nfr/."""
import csv
import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location('nfr03_summary', Path(__file__).parent / 'nfr' / 'nfr03_summary.py')
nfr03 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(nfr03)
TEMPLATE = Path(__file__).resolve().parents[1] / 'docs' / 'nfr' / 'nfr03_results_template.csv'


def row(code, group, completed='yes', assisted='no', time='100', q='4', moment='', first_time='yes'):
    return {'participant': code, 'group': group, 'first_time_user': first_time, 'completed': completed,
            'assisted': assisted, 'time_seconds': time, 'q1_easy': q, 'q2_knew_next_step': q,
            'q3_clear_labels': q, 'q4_confident': q, 'most_confusing_moment': moment}


def write(tmp_path, rows):
    path = tmp_path / 'nfr03_results.csv'
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(row('S1', 'S')))
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_four_of_five_unaided_successes_meet_the_target():
    rows = [row(f'S{i}', 'S', time=str(60 * i)) for i in range(1, 5)] + [row('S5', 'S', assisted='yes')]
    s = nfr03.summarise(rows)['S']
    assert (s['participants'], s['unaided_successes'], s['met']) == (5, 4, True)
    assert s['median_time_seconds'] == 150      # median of 60, 120, 180, 240 (successful tasks only)


def test_three_of_five_does_not_meet_and_assistance_counts_as_failure():
    rows = [row(f'R{i}', 'R') for i in range(1, 4)] + [row('R4', 'R', completed='no'), row('R5', 'R', assisted='yes')]
    s = nfr03.summarise(rows)['R']
    assert (s['unaided_successes'], s['met']) == (3, False)


def test_fewer_than_five_participants_is_never_reported_as_met():
    s = nfr03.summarise([row(f'S{i}', 'S') for i in range(1, 5)])['S']
    assert s['complete_sample'] is False and s['met'] is False


def test_missing_results_file_reports_no_results(tmp_path, capsys):
    assert nfr03.main(tmp_path / 'nfr03_results.csv') == 1
    assert 'No results yet' in capsys.readouterr().out


def test_the_empty_template_reports_incomplete_not_failed(tmp_path, capsys):
    path = tmp_path / 'nfr03_results.csv'
    path.write_text(TEMPLATE.read_text(encoding='utf-8'), encoding='utf-8')
    assert nfr03.main(path) == 1
    out = capsys.readouterr().out
    assert out.count('INCOMPLETE (0 of 5') == 2 and 'NOT MET' not in out
    assert out.count('not yet run: 5') == 2


def test_template_lists_five_students_and_five_recruiters_with_no_outcomes():
    rows = list(csv.DictReader(TEMPLATE.open(encoding='utf-8')))
    assert [r['participant'] for r in rows] == ['S1', 'S2', 'S3', 'S4', 'S5', 'R1', 'R2', 'R3', 'R4', 'R5']
    assert all(not r['completed'] and not r['assisted'] and not r['time_seconds'] for r in rows)


def test_participants_who_are_not_first_time_users_are_not_counted():
    rows = [row(f'S{i}', 'S') for i in range(1, 5)] + [row('S5', 'S', first_time='no')]
    s = nfr03.summarise(rows)['S']
    assert (s['participants'], s['excluded_not_first_time'], s['met']) == (4, 1, False)


def test_a_task_over_ten_minutes_is_a_failure():
    rows = [row(f'R{i}', 'R') for i in range(1, 4)] + [row('R4', 'R', time='601'), row('R5', 'R', time='600')]
    s = nfr03.summarise(rows)['R']
    assert (s['unaided_successes'], s['met']) == (4, True)
    assert nfr03.summarise(rows[:3] + [row('R4', 'R', time='601'), row('R5', 'R', time='700')])['R']['met'] is False


def test_both_groups_met_exits_zero(tmp_path, capsys):
    rows = [row(f'S{i}', 'S') for i in range(1, 6)] + [row(f'R{i}', 'R') for i in range(1, 6)]
    assert nfr03.main(write(tmp_path, rows)) == 0
    assert capsys.readouterr().out.count('-> MET') == 2


def test_repeated_code_or_code_in_the_wrong_group_is_rejected(tmp_path, capsys):
    rows = [row('S1', 'S'), row('S1', 'S'), row('R1', 'S'), row('S3', 'S', completed='maybe')]
    assert nfr03.main(write(tmp_path, rows)) == 2
    out = capsys.readouterr().out
    assert 'S1 appears twice' in out and 'R1 is not in its group' in out and 'completed must be yes or no' in out
