#!/usr/bin/env python3
"""Offline fixtures for the Cloudflare NFL score port and its watcher classifier."""
import ast
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / 'workers/cf-move/jobs/src/entry.py'
TREE = ast.parse(SOURCE.read_text())
PORT = next(ast.literal_eval(n.value) for n in TREE.body if isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == 'NFL_PORT' for t in n.targets))
HOME, AWAY = 'New England Patriots', 'Minnesota Vikings'
NOW = datetime.now(timezone.utc)
KICK = (NOW - timedelta(hours=3)).isoformat()
GAME = {'id': 'fixture-game', 'sport_key': 'americanfootball_nfl', 'home_team': HOME,
        'away_team': AWAY, 'commence_time': KICK, 'completed': True,
        'scores': [{'name': HOME, 'score': '27'}, {'name': AWAY, 'score': '24'}]}
ERROR = {'message': 'Usage quota has been reached', 'error_code': 'OUT_OF_USAGE_CREDITS'}


def fixture(prior, state, incoming, status=''):
    calls = []
    event = {'status': {'type': {'state': state, 'completed': state == 'post', 'name': status}},
             'competitions': [{'competitors': [
                 {'homeAway': 'home', 'team': {'displayName': HOME}},
                 {'homeAway': 'away', 'team': {'displayName': AWAY}}]}]}
    def urlopen(req, **_):
        provider = 'odds' if 'the-odds-api.com' in req.full_url else 'espn'
        calls.append(provider)
        return io.BytesIO(json.dumps(incoming if provider == 'odds' else {'events': [event]}).encode())
    cwd = os.getcwd()
    with tempfile.TemporaryDirectory() as root:
        try:
            os.chdir(root)
            p = Path('nfl_scores.json')
            p.write_text(json.dumps({'games': prior}))
            before = p.read_bytes()
            output = io.StringIO()
            code = 0
            with patch('urllib.request.urlopen', urlopen), patch.dict(os.environ, THE_ODDS_API_KEY='fixture-only'), contextlib.redirect_stdout(output):
                try:
                    exec(compile(PORT, 'nfl_port_fixture', 'exec'), {})
                except SystemExit as e:
                    code = e.code
            after = p.read_bytes()
            return code, calls, json.loads(after) if after != before else None, output.getvalue()
        finally:
            os.chdir(cwd)


class ScoresTest(unittest.TestCase):
    def test_old_quota_object_waits_for_real_eligibility(self):
        self.assertEqual(fixture(ERROR, 'post', [GAME])[:3], (0, ['espn'], None))

    def test_real_live_gate_reseeds_quota_object_or_invalid_rows(self):
        for prior in (ERROR, [None, 'junk', dict(GAME, commence_time='2026-01-01T00:00:00')]):
            with self.subTest(prior=prior):
                code, calls, result, log = fixture(prior, 'in', [GAME])
                self.assertEqual((code, calls, result['games']), (0, ['espn', 'odds'], [GAME]))
                self.assertNotIn('fixture-only', log)

    def test_valid_chase_lands_final_and_stops(self):
        self.assertEqual(fixture([dict(GAME, completed=False)], 'post', [GAME])[2]['games'], [GAME])
        self.assertEqual(fixture([GAME], 'post', [GAME])[:3], (0, ['espn'], None))

    def test_cancelled_game_spends_nothing(self):
        self.assertEqual(fixture([dict(GAME, completed=False)], 'post', [GAME], 'STATUS_POSTPONED')[:3],
                         (0, ['espn'], None))

    def test_invalid_or_unrelated_incoming_leaves_old_bytes(self):
        for body in (ERROR, [], [GAME, None], [dict(GAME, scores=None)],
                     [dict(GAME, away_team='Other')], [dict(GAME, sport_key='not_nfl')]):
            for prior in (ERROR, [GAME]):
                with self.subTest(body=body, prior=prior):
                    code, calls, result, log = fixture(prior, 'in', body)
                    self.assertEqual((code, calls, result), (1, ['espn', 'odds'], None))
                    self.assertNotIn('fixture-only', log)

    def test_watcher_alerts_real_errors_and_score_exit_not_clean_idle(self):
        node = next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == 'job_report_failed')
        local = {}
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), 'exec'), local)
        failed = local['job_report_failed']
        self.assertTrue(failed('nfl_scores', {'decision': 'idle - no pull', 'errors': [['x', 'crash']]}))
        self.assertTrue(failed('nfl_scores', {'exits': [['x', '1']]}))
        self.assertTrue(failed('predictions', {'error': 'hard failure'}))
        self.assertFalse(failed('nfl_scores', {'decision': 'idle - no pull', 'errors': [], 'exits': []}))
        self.assertFalse(failed('record_final', {'exits': [['x', '12']]}))


if __name__ == '__main__':
    unittest.main()
