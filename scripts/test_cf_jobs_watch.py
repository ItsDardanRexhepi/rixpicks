#!/usr/bin/env python3
"""rixpicks-jobs Worker (workers/cf-move/jobs/src/entry.py): the publish gate and the watcher.

1. run_cmds leaves sys.argv as it found it, so the gate's ticket check never runs
   validate_ticket_data.py with the last job's arguments (futures.json --write -> usage, exit 2,
   "ticket data files valid" failing, a false HOLD).
2. run_ticket_validator runs the validator with no arguments whatever argv was left behind, and
   restores argv.
3. alert_plan: a problem alerts once per 6h. Its cooldown survives the ticks where the problem is
   missing (the hourly key/credit checks, a flapping gate), so those no longer re-alert each hour or
   each flap; a key is forgotten once its cooldown has run out with the problem gone.
4. raise_alerts: a repeat alert comments on the open issue for that key; a closed or unknown issue
   gets a new one, whose number is kept.
The Worker's Cloudflare imports (workers, js, pyodide.ffi) are stubbed; nothing touches the network.
Run: python3 scripts/test_cf_jobs_watch.py   (exit 1 on any failure)
"""
import asyncio, os, sys, tempfile, types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENTRY = os.path.join(ROOT, 'workers', 'cf-move', 'jobs', 'src', 'entry.py')

failures = []
def check(label, ok, detail=''):
    if not ok:
        failures.append(label + (': ' + str(detail)[:300] if detail != '' else ''))
    print(f"{'OK  ' if ok else 'FAIL'} {label}" + ('' if ok or detail == '' else f'  [{str(detail)[:300]}]'))

# --- stub the Cloudflare runtime modules, then load entry.py as a plain module
w = types.ModuleType('workers'); w.WorkerEntrypoint = object
js = types.ModuleType('js')
for n in ('fetch', 'Object', 'AbortController', 'setTimeout', 'clearTimeout'):
    setattr(js, n, None)
py = types.ModuleType('pyodide'); ffi = types.ModuleType('pyodide.ffi'); ffi.to_js = lambda *a, **k: None
sys.modules.update({'workers': w, 'js': js, 'pyodide': py, 'pyodide.ffi': ffi})
src = open(ENTRY).read()
E = types.ModuleType('rp_jobs_entry')
exec(compile(src, ENTRY, 'exec'), E.__dict__)

# 1 + 2: argv
with tempfile.TemporaryDirectory() as d:
    os.makedirs(os.path.join(d, 'scripts'))
    probe = os.path.join(d, 'scripts', 'validate_ticket_data.py')
    with open(probe, 'w') as f:
        f.write('import sys\nif sys.argv[1:]:\n    print("usage"); sys.exit(2)\nprint("TICKET DATA OK")\n')
    job = os.path.join(d, 'scripts', 'job.py')
    with open(job, 'w') as f:
        f.write('import sys\nprint("job", sys.argv[1:])\n')
    E.ROOT = d
    cwd, argv0, path0 = os.getcwd(), list(sys.argv), list(sys.path)
    try:
        before = sys.argv
        rep = {}
        E.run_cmds([['scripts/job.py', 'futures.json', '--write']], rep)
        check('run_cmds restores sys.argv after a job', sys.argv is before and sys.argv == argv0, sys.argv)
        check('run_cmds still ran the job with its own argv', "['futures.json', '--write']" in rep.get('log_tail', ''), rep)
        rep = {}
        E.run_cmds([['scripts/validate_ticket_data.py', '--write']], rep)
        check('run_cmds restores sys.argv after a job that exits non-zero', sys.argv == argv0, sys.argv)
        check('a non-zero exit is still reported', rep.get('exits') == [['scripts/validate_ticket_data.py', '2']], rep)
        sys.argv = ['scripts/x.py', 'futures.json', '--write']   # what a leaky job used to leave behind
        out = E.run_ticket_validator()
        check('gate validator runs with no arguments whatever argv was left', 'TICKET DATA OK' in out, out)
        check('gate validator puts argv back', sys.argv == ['scripts/x.py', 'futures.json', '--write'], sys.argv)
    finally:
        os.chdir(cwd); sys.argv = argv0; sys.path[:] = path0

# 3: alert_plan cooldown
H = 3600
st = {}
alerts = []
gate = {'gate-held': 'Publish gate is HELD: ticket data files valid'}
hourly = {'odds-credits': 'Odds API credits low: 0 remaining (pulls stop at 200)'}
t0 = 1_800_000_000
for i in range(12 * 24):                # 24 hours of 5-minute ticks
    now = t0 + i * 300
    probs = {}
    if i % 3 != 2:                      # the gate flaps: held two ticks in three
        probs.update(gate)
    if (i % 12) == 0:                   # the credit check runs in the first tick of each hour only
        probs.update(hourly)
    new, st = E.alert_plan(probs, st, now)
    alerts += [(now, k) for k, _ in new]
g = [t for t, k in alerts if k == 'gate-held']
o = [t for t, k in alerts if k == 'odds-credits']
check('a flapping gate alerts once per 6h over a day (4), not every flap', len(g) == 4, len(g))
check('an hourly-only check alerts once per 6h over a day (4), not every hour', len(o) == 4, len(o))
check('repeats are at least 6h apart', all(b - a > 6 * H for a, b in zip(g, g[1:])) and all(b - a > 6 * H for a, b in zip(o, o[1:])), (g, o))
new, st2 = E.alert_plan({}, st, t0 + 24 * H + 7 * H)
check('a key is forgotten once its cooldown runs out with the problem gone', st2['alerted'] == {}, st2)
new, st3 = E.alert_plan({'x': 'm'}, {'alerted': {'x': t0}}, t0 + H)
check('a lasting problem inside its cooldown does not alert', new == [] and st3['alerted'] == {'x': t0}, (new, st3))
new, st4 = E.alert_plan({'x': 'm'}, {'alerted': {'x': t0}, 'issues': {'x': 7}}, t0 + 7 * H)
check('after the cooldown it alerts again and keeps the issue number', new == [('x', 'm')] and st4['issues'] == {'x': 7}, (new, st4))
new, st5 = E.alert_plan({'x': 'm'}, {'alerted': {'x': t0}}, t0 + 7 * H)
check('state written by the old watcher (no issues map) is read', new == [('x', 'm')] and st5['issues'] == {}, st5)

# 4: raise_alerts
calls = []
open_state = {}
async def fake_gh(env, method, path, body=None):
    calls.append((method, path, body))
    if method == 'GET' and path.startswith('issues/'):
        n = int(path.split('/')[1])
        return 200, {'number': n, 'state': open_state.get(n, 'closed')}
    if method == 'POST' and path == 'issues':
        return 201, {'number': 900 + len(calls)}
    return 201, {}
E.gh = fake_gh
s = {'alerted': {}, 'issues': {}}
asyncio.run(E.raise_alerts(None, [('gate-held', 'Publish gate is HELD: x')], s))
check('first alert opens an issue and records its number', calls[-1][:2] == ('POST', 'issues') and s['issues'].get('gate-held') == 901, (calls, s))
num = s['issues']['gate-held']; open_state[num] = 'open'; calls.clear()
asyncio.run(E.raise_alerts(None, [('gate-held', 'Publish gate is HELD: x')], s))
check('a repeat on an open issue comments on it, no new issue',
      [c[:2] for c in calls] == [('GET', 'issues/%d' % num), ('POST', 'issues/%d/comments' % num)] and s['issues']['gate-held'] == num, calls)
open_state[num] = 'closed'; calls.clear()
asyncio.run(E.raise_alerts(None, [('gate-held', 'Publish gate is HELD: x')], s))
check('a repeat after the issue was closed opens a new one', calls[-1][:2] == ('POST', 'issues') and s['issues']['gate-held'] != num, (calls, s))
check('the issue title keeps the [cf-watch] prefix', str(calls[-1][2].get('title', '')).startswith('[cf-watch] Publish gate is HELD'), calls[-1])

# the lapsed sep29 token is no longer watched
check('the lapsed rixpicks-push-sep29 token is not watched', '("rixpicks-push-sep29 token"' not in src)

print(f'\n{"ALL PASS" if not failures else str(len(failures)) + " FAILED"}')
sys.exit(1 if failures else 0)
