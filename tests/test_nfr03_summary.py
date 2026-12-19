"""Tests for the NFR-03 summary tool. The rows below are made-up test fixtures for the
calculation only; they are not usability results and are never written to docs/nfr/."""
import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location('nfr03_summary', Path(__file__).parent / 'nfr' / 'nfr03_summary.py')
nfr03 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(nfr03)


def row(code, group, completed='yes', assisted='no', time='100', q='4', moment=''):
    return {'participant': code, 'group': group, 'completed': completed, 'assisted': assisted,
            'time_seconds': time, 'q1_easy': q, 'q2_knew_next_step': q, 'q3_clear_labels': q,
            'q4_confident': q, 'most_confusing_moment': moment}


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
