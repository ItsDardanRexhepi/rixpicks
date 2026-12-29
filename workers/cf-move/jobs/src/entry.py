# rixpicks-jobs: runs the UNCHANGED repo Python scripts on Cloudflare cron and commits changed
# output files to main through the GitHub API (repo-scoped token in env.GH_TOKEN). GitHub only stores code.
import io, os, sys, json, time, runpy, hashlib, zipfile, traceback, contextlib, asyncio, re, datetime
import urllib.request, urllib.error
from workers import WorkerEntrypoint
from js import fetch, Object, AbortController, setTimeout, clearTimeout
from pyodide.ffi import to_js

REPO = "ItsDardanRexhepi/rixpicks"
ZIP = "https://codeload.github.com/%s/zip/refs/heads/main" % REPO
SKIP_TOP = {"data", "incidents", "previews", "tests", ".github", ".git", "workers", "node_modules"}
ROOT = "/tmp/repo"
GATE_SRC = r'''# gate-lite: Cloudflare port of scripts/health_gate.js --hold (structural checks, fail closed).
# Node fixture suites are left to CI (tests.yml); script parse uses the rixpicks-gate Worker (acorn).
import re, json, time


def rp_strip_learn(s):
    whole = str(s)
    out = whole
    for ident in ("rpLearnHead", "rpLearn"):
        m = re.search(r'<div\s(?:[^>]*\s)?id="' + ident + r'"[^>]*>', out)
        if not m:
            continue
        depth, end = 1, -1
        for t in re.finditer(r'<div\b|</div>', out[m.end():]):
            depth += -1 if t.group(0) == '</div>' else 1
            if depth == 0:
                end = m.end() + t.end()
                break
        if end < 0 or re.search(r'<(?!/?(?:div|span)\b)', out[m.start():end], re.I):
            return whole
        out = out[:m.start()] + out[end:]
    return out


MARKERS = [
    ('combos module (Same Game Parlays)', 'rpCmbGo'),
    ('rpComboFresh exported global', 'window.rpComboFresh=rpComboFresh;'),
    ('feed wire (live tracker paint)', 'rpFeedWire'),
    ('futures bypass present', 'c.futures===true'),
    ('dingers module fetch', 'slates/wooder_dingers.json'),
    ('tickets module fetch', 'slates/wooder_tickets.json'),
    ('unknown-not-zero guard', 'if(count==null&&(state==="in"||state==="post"))'),
    ("Won/met explainer (How we verify)", "It isn't a verified payout"),
    ('ticket feed client', 'ticket-feed.js'),
]


def local_checks(files, chk, parse_result, ticket_ok):
    """files: dict rel->bytes (snapshot). chk(name, cond, impact) records a check."""
    chk('ticket data files valid', ticket_ok, 'malformed ticket file would break Wooder Ice / Past Tickets')
    try:
        yd = json.loads(files["slates/nfl_rec_yards.json"])
        pl = list((yd.get("players") or {}).values())
        chk('nfl_rec_yards.json parses with numeric players', len(pl) > 0 and all(isinstance(p.get("yards"), (int, float)) and not isinstance(p.get("yards"), bool) for p in pl), 'yards counters show Unavailable')
    except Exception as e:
        chk('nfl_rec_yards.json parses', False, 'yards counters Unavailable: %s' % e)
    raw = files.get("index.html")
    ix = rp_strip_learn(raw.decode("utf-8", "replace")) if raw is not None else ""
    chk('index.html present', raw is not None, 'homepage missing')
    chk('no literal \\n text leak at page bottom', '</div>\\n<script>' not in ix, 'stray backslash-n above ticker')
    chk('ticket boxes carry no repeated fine print', 'c.estimate_note' not in ix and 'c.prices_note' not in ix and 'id="rpWNote"' in ix and ix.find('id="rpWNote"') < ix.find('id="rpWRecWrap"'), 'cluttered ticket boxes')
    chk('builder twins byte-identical', files.get("scripts/build_gh_page_v2.py") is not None and files.get("scripts/build_gh_page_v2.py") == files.get("scripts/_build_nocanon_v2.py"), 'builder twins drift apart')
    n, ok = parse_result.get("n", 0), parse_result.get("ok", False)
    chk('index.html: all %d script blocks parse' % n, ok and n > 0, 'a syntax error blanks page modules')
    nc = files.get("index_nocanon.html")
    if nc is not None:
        t = nc.decode("utf-8", "replace")
        chk('index_nocanon.html is the retired notice', '<meta name="robots" content="noindex">' in t and '<link rel="canonical" href="https://rix-picks.com/">' in t and not re.search(r'<script', t, re.I), 'duplicate homepage served')
    for name, needle in MARKERS:
        chk(name, needle in ix, 'marker missing from built page')
    chk('blank-pregame spec (no Game-not-started text)', 'Game not started' not in ix, 'stale pregame text')
    chk('dingers module mounted exactly once', len(re.findall(r'slates/wooder_dingers\.json', ix)) == 1, 'Dingers card missing or twice')
    trin = ix.find('id="st-trinity"')
    chk('Trinity tab mounted exactly once with her chat', len(re.findall(r'id="st-trinity"', ix)) == 1 and trin >= 0 and ix.find('api.rix-picks.com/trinity', trin) > trin and 'tr-unavailable' not in ix, 'Trinity tab missing or empty')


SERVED_BASE = "https://rix-picks.com"
'''
_g = {}
exec(GATE_SRC, _g)



def sha1(b):
    return hashlib.sha1(b).hexdigest()


class _Hdrs(dict):
    def __init__(self, d=None):
        super().__init__({k.lower(): v for k, v in (d or {}).items()})

    def get(self, k, default=None):
        return dict.get(self, str(k).lower(), default)

    def __getitem__(self, k):
        return dict.__getitem__(self, str(k).lower())

    def __contains__(self, k):
        return dict.__contains__(self, str(k).lower())


class _Resp(io.BytesIO):
    def __init__(self, body, status, url, hdrs=None):
        super().__init__(body)
        self.status = self.code = status
        self.url = url
        self.headers = _Hdrs(hdrs)
        self.msg = ""

    def geturl(self):
        return self.url

    def getcode(self):
        return self.status


def install_shim(cache, misses):
    def urlopen(req, data=None, timeout=None, **kw):
        if isinstance(req, str):
            url, method, hdr, body = req, "GET", {}, data
        else:
            url, method, hdr = req.full_url, req.get_method(), dict(req.header_items())
            body = data if data is not None else req.data
            if body is not None and method == "GET":
                method = "POST"
        key = method + " " + url
        if body is not None:
            if isinstance(body, str):
                body = body.encode()
            key += "\x00" + sha1(bytes(body))
            hdr["__body"] = bytes(body).decode("utf-8", "replace")
        if timeout:
            hdr["__timeout"] = str(timeout)
        if key not in cache:
            misses.append((key, hdr))
            raise urllib.error.URLError("prefetch miss")
        status, body, hd = cache[key]
        if status >= 400:
            raise urllib.error.HTTPError(url, status, "http %s" % status, _Hdrs(hd), io.BytesIO(body))
        return _Resp(body, status, url, hd)
    urllib.request.urlopen = urlopen


async def _one(key, hdr, cache):
    method, url = key.split(" ", 1)
    url = url.split("\x00")[0]
    try:
        hdr = dict(hdr)
        body_s = hdr.pop("__body", None)
        tmo = float(hdr.pop("__timeout", "12") or 12)
        ctl = AbortController.new()
        tid = setTimeout(lambda: ctl.abort(), int(min(max(tmo, 12), 100) * 1000))
        h = {"User-Agent": "Mozilla/5.0"}
        h.update({k: v for k, v in hdr.items() if k.lower() != "host"})
        opts = {"method": method, "headers": h, "signal": ctl.signal, "redirect": "follow"}
        if body_s is not None:
            opts["body"] = body_s
        init = to_js(opts, dict_converter=Object.fromEntries)
        r = await fetch(url, init)
        clearTimeout(tid)
        body = bytes((await r.arrayBuffer()).to_py())[:4500000] if method != "HEAD" else b""
        hd = {}
        try:
            for pair in r.headers.entries():
                hd[str(pair[0])] = str(pair[1])
        except Exception:
            pass
        cache[key] = (int(r.status), body, hd)
    except Exception:
        cache[key] = (599, b"", {})


async def prefetch(todo, cache):
    for i in range(0, len(todo), 12):
        await asyncio.gather(*[_one(k, h, cache) for k, h in todo[i:i + 12]])


async def snapshot():
    resp = await fetch(ZIP)
    if resp.status != 200:
        raise RuntimeError("zip %s" % resp.status)
    z = zipfile.ZipFile(io.BytesIO(bytes((await resp.arrayBuffer()).to_py())))
    orig = {}
    for info in z.infolist():
        if info.is_dir():
            continue
        rel = info.filename.split("/", 1)[1] if "/" in info.filename else info.filename
        top = rel.split("/", 1)[0]
        if top in SKIP_TOP or (info.file_size > 3000000 and top != "scripts"):
            continue
        orig[rel] = z.read(info)
    return orig


def restore(orig):
    for dp, dn, fn in os.walk(ROOT):
        for name in fn:
            p = os.path.join(dp, name)
            rel = os.path.relpath(p, ROOT)
            if rel.startswith("scripts/") or rel.startswith("__pycache__"):
                continue
            if rel not in orig:
                os.remove(p)
    for rel, data in orig.items():
        p = os.path.join(ROOT, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)


def run_cmds(cmds, rep):
    out = io.StringIO()
    os.chdir(ROOT)
    sys.path[:0] = [ROOT + "/scripts", ROOT]
    # sys.argv is process-wide in the isolate: a job's argv left in place made the next gate check run
    # validate_ticket_data.py with that job's arguments (futures.json --write), exit 2 on usage, and read
    # as "ticket data files valid" failing - the false publish-gate HOLD. Put it back after every command.
    saved_argv = sys.argv
    try:
        for argv in cmds:
            sys.argv = list(argv)
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                    runpy.run_path(argv[0], run_name="__main__")
            except SystemExit as e:
                if e.code not in (0, None):
                    rep.setdefault("exits", []).append([argv[0], str(e.code)])
            except Exception:
                rep.setdefault("errors", []).append([argv[0], traceback.format_exc()[-400:]])
            finally:
                sys.argv = saved_argv
    finally:
        sys.argv = saved_argv
    rep["log_tail"] = out.getvalue()[-300:]


def run_ticket_validator():
    """Run scripts/validate_ticket_data.py in check mode (no arguments, whatever argv a job left behind)
    and return its output. sys.argv is restored afterwards."""
    buf = io.StringIO()
    saved_argv = sys.argv
    sys.argv = ["scripts/validate_ticket_data.py"]
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            runpy.run_path("scripts/validate_ticket_data.py", run_name="__main__")
    except SystemExit:
        pass
    finally:
        sys.argv = saved_argv
    return buf.getvalue()


def read(rel):
    try:
        with open(os.path.join(ROOT, rel), "rb") as f:
            return f.read()
    except Exception:
        return None


# ---------------- change gating (ports of the workflow's commit-only-on-change logic) ----------------
def fl_norm(raw, key):
    try:
        d = json.loads(raw)
    except Exception:
        return ""
    rows = [d] if isinstance(d, dict) else d
    if isinstance(d, dict):
        d.pop(key, None)
    for r in rows:
        if isinstance(r, dict):
            r.pop(key, None)
            for v in r.values():
                if isinstance(v, dict):
                    v.pop(key, None)
    return json.dumps(d, sort_keys=True)


def max_quoted(raw):
    try:
        d = json.loads(raw)
    except Exception:
        return None
    qs = []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "quoted_at" and isinstance(v, str):
                    qs.append(v)
                else:
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(d)
    return max(qs) if qs else None


def decide_wooder_td(orig):
    old_live, new_live = orig.get("slates/nfl_live.json"), read("slates/nfl_live.json")
    old_fut, new_fut = orig.get("futures.json"), read("futures.json")
    if new_live is None or new_fut is None:
        return [], "missing output"
    ch = fl_norm(old_live or b"", "generated_at") != fl_norm(new_live, "generated_at") or fl_norm(old_fut or b"", "quoted_at") != fl_norm(new_fut, "quoted_at")
    o, n = max_quoted(old_fut or b""), max_quoted(new_fut)
    beat = False
    try:
        beat = bool((o and n and (datetime.datetime.fromisoformat(n) - datetime.datetime.fromisoformat(o)).total_seconds() > 600) or (n and not o))
    except Exception:
        pass
    if not (ch or beat):
        return [], "idle - feeds unchanged"
    msg = "fast loop: td tracker + futures quotes %s UTC [cf-jobs]" % time.strftime("%H:%M", time.gmtime())
    return [("slates/nfl_live.json", new_live), ("futures.json", new_fut)], msg


NFL_PORT = r'''# Python port of scripts/nfl_scores_confirm.sh (same gates, same output). No URL or key is ever printed.
import json, os, sys, urllib.request
from datetime import datetime, timezone, timedelta
KEY = os.environ.get("THE_ODDS_API_KEY", "")
if not KEY:
    print("THE_ODDS_API_KEY missing"); sys.exit(1)
CHASE_HOURS = 5
ESPN = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
try:
    d = json.load(urllib.request.urlopen(urllib.request.Request(ESPN, headers={"User-Agent": "Mozilla/5.0"}), timeout=15))
except Exception as e:
    print("ESPN gate unavailable - skipping cycle, no credit spent (%s)" % type(e).__name__); sys.exit(0)
events = d.get("events", [])
live = sum(1 for e in events if e["status"]["type"]["state"] == "in")
try:
    games = json.load(open("nfl_scores.json")).get("games") or []
except Exception:
    games = []
NOPE = ("POSTPONED", "CANCELED", "CANCELLED", "SUSPENDED")
espn = {}
for e in events:
    try:
        st = e["status"]["type"]; c = e["competitions"][0]["competitors"]
        side = {x["homeAway"]: x["team"]["displayName"].lower() for x in c}
        espn[(side["home"], side["away"])] = st
    except (KeyError, IndexError, TypeError):
        continue
def played(st):
    name = str(st.get("name") or "").upper() + " " + str(st.get("description") or "").upper()
    if any(w in name for w in NOPE):
        return False
    return st.get("state") == "in" or (st.get("state") == "post" and st.get("completed") is True)
now = datetime.now(timezone.utc); win = timedelta(hours=CHASE_HOURS); chase = 0
for g in games:
    try:
        ko = datetime.fromisoformat(str(g.get("commence_time")).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        continue
    if g.get("completed") or not timedelta(0) <= now - ko <= win:
        continue
    st = espn.get((str(g.get("home_team", "")).lower(), str(g.get("away_team", "")).lower()))
    if st is not None and played(st):
        chase += 1
if live == 0 and chase == 0:
    print("no live NFL - no credit spent"); sys.exit(0)
if live == 0:
    print("no live NFL; %d started game(s) not yet final - one confirm pull" % chase)
try:
    raw = json.load(urllib.request.urlopen(urllib.request.Request(
        "https://api.the-odds-api.com/v4/sports/americanfootball_nfl/scores/?daysFrom=1&apiKey=" + KEY), timeout=25))
except Exception as e:
    print("odds scores pull failed (%s) - nfl_scores.json unchanged" % getattr(e, "code", type(e).__name__)); sys.exit(1)
out = {"pulled_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
       "source": "the-odds-api v4 nfl scores (daysFrom=1)", "games": raw}
json.dump(out, open("nfl_scores.json", "w"), indent=1)
print("nfl_scores.json: %d games" % len(raw))
'''


def prep_nfl_scores(env):
    os.environ["THE_ODDS_API_KEY"] = str(getattr(env, "THE_ODDS_API_KEY", "") or "")
    os.makedirs(ROOT + "/scripts", exist_ok=True)
    with open(ROOT + "/scripts/_cf_nfl_scores.py", "w") as f:
        f.write(NFL_PORT)


def decide_nfl_scores(orig):
    p = "nfl_scores.json"
    new = read(p)
    if new is None or new == orig.get(p):
        return [], "idle - no pull"
    return [(p, new)], "nfl scores confirm %s UTC [cf-jobs]" % time.strftime("%H:%M", time.gmtime())


def decide_official_video(orig):
    old, new = orig.get("slates/official_video.json"), read("slates/official_video.json")
    if new is None:
        return [], "missing output"
    if fl_norm(old or b"", "generated_at") == fl_norm(new, "generated_at"):
        return [], "idle - feed unchanged"
    return [("slates/official_video.json", new)], "official video %s UTC [cf-jobs]" % time.strftime("%H:%M", time.gmtime())


def decide_rec_yards(orig):
    p = "slates/nfl_rec_yards.json"
    old, new = orig.get(p), read(p)
    if new is None:
        return [], "missing output"
    try:
        o = json.loads(old or b"{}")
        n = json.loads(new)
        same = o.get("players") == n.get("players")
        age = (datetime.datetime.fromisoformat(n["fetched_at"].replace("Z", "+00:00")) - datetime.datetime.fromisoformat(o["fetched_at"].replace("Z", "+00:00"))).total_seconds()
    except Exception:
        same, age = False, 0
    if same and age < 7 * 3600:
        return [], "idle - players unchanged"
    return [(p, new)], "nfl rec-yards sidecar %s UTC [cf-jobs]" % time.strftime("%m-%d %H:%M", time.gmtime())


PROBE = r'''import json, urllib.request
for u in ["https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard", "https://site.web.api.espn.com/apis/common/v3/sports/football/nfl/statistics/byathlete?season=2026&seasontype=2&limit=5"]:
    try:
        d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=15))
        print("OK", u[:45], "events" in d and len(d["events"]))
    except Exception as e:
        print("ERR", u[:45], getattr(e, "code", type(e).__name__))
'''


def prep_probe(env):
    os.makedirs(ROOT + "/scripts", exist_ok=True)
    open(ROOT + "/scripts/_cf_probe.py", "w").write(PROBE)


EXTRAS_PORT = r'''# Python port of scripts/extras_pull.sh (same sports, same output). Never prints the URL or key.
import json, os, sys, urllib.request, urllib.error
from datetime import datetime, timezone
KEY = os.environ.get("THE_ODDS_API_KEY", "")
if not KEY:
    print("THE_ODDS_API_KEY missing"); sys.exit(1)
out = {"pulled_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "sports": {}}
ok = 0
for s in ["soccer_usa_mls", "mma_mixed_martial_arts", "boxing_boxing"]:
    url = "https://api.the-odds-api.com/v4/sports/%s/odds/?regions=us&markets=h2h&oddsFormat=american&apiKey=%s" % (s, KEY)
    code, body = 0, b""
    try:
        r = urllib.request.urlopen(url, timeout=25)
        code, body = r.status, r.read()
    except urllib.error.HTTPError as e:
        code, body = e.code, e.read()
    except Exception:
        code = 599
    d = None
    try:
        d = json.loads(body)
    except Exception:
        pass
    if code == 200 and isinstance(d, list):
        out["sports"][s] = d
        ok += 1
    else:
        print("WARN extras pull %s: HTTP %s" % (s, code))
        out["sports"][s] = {"error": "HTTP %s" % code, "detail": d if isinstance(d, dict) else {"body": body.decode("utf-8", "replace")[:200]}}
json.dump(out, open("extras_books.json", "w"), indent=1)
print("extras_books.json written, ok sports:", ok)
if ok < 1:
    print("EXTRAS PULL TOTAL FAILURE - all sports errored"); sys.exit(1)
'''


def prep_extras(env):
    os.environ["THE_ODDS_API_KEY"] = str(getattr(env, "THE_ODDS_API_KEY", "") or "")
    os.makedirs(ROOT + "/scripts", exist_ok=True)
    open(ROOT + "/scripts/_cf_extras.py", "w").write(EXTRAS_PORT)


def decide_extras(orig):
    p = "extras_books.json"
    new = read(p)
    if new is None or new == orig.get(p):
        return [], "idle - no pull"
    try:
        sp = json.loads(new)["sports"]
        if not any(isinstance(v, list) for v in sp.values()):
            return [], "total failure - not committed"
    except Exception:
        return [], "bad output"
    return [(p, new)], "extras: book sweep %s UTC [cf-jobs]" % time.strftime("%Y-%m-%d %H:%M", time.gmtime())


def prep_predictions(env):
    tok = str(getattr(env, "NIM_CLIENT_TOKEN", "") or "")
    with open("/tmp/.nim_client_token", "w") as f:
        f.write(tok)


def decide_predictions(orig):
    files = []
    for p in ("slates/predictions.json", "predictions_ledger.json"):
        new = read(p)
        if new is not None and new != orig.get(p):
            files.append((p, new))
    if not files:
        return [], "idle - no change"
    return files, "predictions %s UTC [cf-jobs]" % time.strftime("%H:%M", time.gmtime())


REFRESH_PORT = r'''# Python port of scripts/refresh.sh (odds_refresh), same order, same gates. Never prints keys or URLs.
import io, os, sys, json, glob, runpy, contextlib, datetime, re
from zoneinfo import ZoneInfo

class Exit(Exception):
    def __init__(self, code):
        self.code = code

RES = {"files": [], "msg": "", "exit": 0, "held": [], "log": []}
def log(s):
    RES["log"].append(str(s)[:300])
def finish(code):
    RES["exit"] = code
    json.dump(RES, open("/tmp/_refresh_result.json", "w"))
    sys.exit(code)

T = "/tmp"
OPS = os.path.expanduser("~/.rixpicks-ops")
QUOTA = OPS + "/odds_quota.json"
COUNT_FILE = ".odds_refresh_count.json"
LEDGER = T + "/odds_credits_gha.jsonl"
for p in (LEDGER, T + "/odds_prefill.err", T + "/odds_prefill_st.err", T + "/props_err.txt"):
    try: os.remove(p)
    except OSError: pass
os.makedirs(OPS, exist_ok=True)
PT = ZoneInfo("America/Los_Angeles")
TODAY = datetime.datetime.now(PT).strftime("%Y-%m-%d")

def py(script, *args, env=None):
    out, err = io.StringIO(), io.StringIO()
    old_argv, old_env = sys.argv, dict(os.environ)
    sys.argv = [script] + list(args)
    if env:
        os.environ.update(env)
    rc = 0
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            runpy.run_path(script, run_name="__main__")
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    except Exception as e:
        rc = 1
        err.write("EXC %s\n" % type(e).__name__)
    finally:
        sys.argv = old_argv
        os.environ.clear(); os.environ.update(old_env)
    return rc, out.getvalue(), err.getvalue()

def read_json(p, d=None):
    try: return json.load(open(p))
    except Exception: return d

# ---- quota / count state
COUNT = int((read_json(COUNT_FILE, {}) or {}).get(TODAY, 0))
def reading():
    rc, o, e = py("scripts/ops_quota.py", "reading", QUOTA, COUNT_FILE)
    return o.strip()
LASTREM_PRE = reading()
def tripwire(v):
    if v and v.isdigit() and int(v) < 200:
        log("HARD CAP TRIPWIRE: provider monthly quota nearly exhausted (200 remaining)")
        finish(1)
tripwire(LASTREM_PRE)

# ---- game window (ESPN, free)
import urllib.request
def game_window():
    now = datetime.datetime.now()
    reg = read_json("config_leagues.json")["leagues"]
    man = read_json("manifest.json")
    for v in reg.values():
        lg = v.get("espn")
        if not lg: continue
        prm = "&" + v["espn_params"] if v.get("espn_params") else ""
        try:
            d = json.load(urllib.request.urlopen("https://site.api.espn.com/apis/site/v2/sports/%s/scoreboard?dates=%s" % (lg, now.strftime("%Y%m%d")) + prm, timeout=15))
        except Exception:
            continue
        for e in d.get("events", []):
            comps = []
            if e.get("competitions"): comps.append(e["competitions"][0])
            for g in e.get("groupings", []):
                comps.extend(g.get("competitions") or [])
            for c in comps:
                st = (c.get("status") or {}).get("type") or {}
                dt = datetime.datetime.fromisoformat(e["date"].replace("Z", "+00:00")).astimezone(PT).replace(tzinfo=None) if e.get("date") else now
                if st.get("state") == "in" or (st.get("state") == "pre" and 0 <= (dt - now).total_seconds() <= 7200):
                    return True
    return False
if not game_window():
    log("no live/imminent game - skip"); finish(0)
if not os.environ.get("THE_ODDS_API_KEY"):
    log("THE_ODDS_API_KEY secret missing - skip"); finish(0)

# ---- pre-pull card hash check
rc, o, e = py("scripts/polymarket_feed.py", "manifest.json", "--verify-hash")
if rc == 3:
    log("CARD HOLD: manifest.json pick_content_hash does not match its picks - held before any paid odds pull")
    RES["held"].append("verify-hash"); finish(3)
elif rc != 0:
    log("pre-pull card check failed (exit %s)" % rc)

if not LASTREM_PRE:
    h = None
    try:
        r = urllib.request.urlopen("https://api.the-odds-api.com/v4/sports/?apiKey=" + os.environ["THE_ODDS_API_KEY"], timeout=20)
        h = r.headers.get("x-requests-remaining")
    except Exception:
        h = None
    LASTREM_PRE = str(h).strip() if h and str(h).strip().isdigit() else ""
    if not LASTREM_PRE:
        log("QUOTA READING UNAVAILABLE: no provider credit reading - no paid pull without one"); finish(1)
    py("scripts/ops_quota.py", "record", QUOTA, LASTREM_PRE)
    log("quota: free reading taken and recorded")
    tripwire(LASTREM_PRE)

man = read_json("manifest.json")
reg = read_json("config_leagues.json")["leagues"]
SPORTS = sorted({(reg.get(p.get("league", "")) or {}).get("odds_api") or "baseball_mlb" for p in man["picks"]})

rc, o, e = py("scripts/odds_prefill.py", *SPORTS, env={"ODDS_CREDITS_LEDGER": LEDGER})
open(T + "/odds_prefill.err", "w").write(e)
if rc != 0:
    log("odds_prefill failed rc=%s" % rc); finish(rc or 1)
import shutil
shutil.copy(T + "/odds_prefill.json", "slates/odds_prefill.json")

rc, o, e = py("scripts/odds_prefill_st.py", *SPORTS, env={"ODDS_CREDITS_LEDGER": LEDGER, "ODDS_PREFILL_ST_OUT": "slates/odds_prefill_st.json", "ODDS_PREFILL_ST_SNAPSHOT": "slates/odds_prefill_st_pregame.json"})
open(T + "/odds_prefill_st.err", "w").write(e)
if rc != 0:
    if "credit cap" in e:
        log("ST BUDGET BREACH - hard fail"); finish(1)
    log("odds_prefill_st failed - keeping last st file")

# props args
try: d = read_json("slates/odds_prefill_st.json", []) or []
except Exception: d = []
nowu = datetime.datetime.now(datetime.timezone.utc)
by = {}
for r in d:
    sp, ev = r.get("sport"), r.get("provider_event_id")
    if sp not in ("americanfootball_nfl", "baseball_mlb") or not ev: continue
    try: ct = datetime.datetime.fromisoformat((r.get("commence") or "").replace("Z", "+00:00"))
    except Exception: continue
    if (ct - nowu).total_seconds() > 7200 or (nowu - ct).total_seconds() > 14400: continue
    by.setdefault(sp, [])
    if ev not in by[sp]: by[sp].append(ev)
for sp, ids in by.items():
    rc, o, e = py("scripts/odds_prefill_props.py", sp, *ids, env={"ODDS_CREDITS_LEDGER": LEDGER})
    if rc != 0:
        if "credit cap" in e:
            log("PROPS BUDGET BREACH - hard fail"); finish(1)
        log("props prefill failed: %s" % sp)

m = re.findall(r"credits remaining ([0-9]*)", open(T + "/odds_prefill.err").read()) if os.path.exists(T + "/odds_prefill.err") else []
if m and m[-1]:
    py("scripts/ops_quota.py", "record", QUOTA, m[-1])

def bump_count():
    d = read_json(COUNT_FILE, {}) or {}
    d[TODAY] = d.get(TODAY, 0) + 1
    d.pop("last_remaining", None)
    json.dump(d, open(COUNT_FILE, "w"))

py("scripts/move_cause.py")
py("scripts/futures_quotes.py", "futures.json", "--write")
py("scripts/wooder_td_feed.py", "slates/nfl_latest.json", "slates/nfl_live.json")
py("scripts/live_games.py", "slates/live_games.json")

CARD_HOLD = []
def feed(name, *args):
    rc, o, e = py("scripts/" + name, *args)
    if rc == 3:
        CARD_HOLD.append(name); log("CARD HOLD: %s refused manifest.json" % name)
    elif rc != 0:
        log("%s failed - keeping last manifest" % name)
feed("polymarket_feed.py", "manifest.json")
feed("prediction_feed.py", "manifest.json", "slates/prediction_markets.json")
if not CARD_HOLD:
    rc, o, e = py("scripts/build_gh_page_v2.py", "manifest.json", "index.html", env={"RP_REFRESH": "1"})
    if rc == 3:
        CARD_HOLD.append("build_gh_page_v2.py"); log("CARD HOLD: the builder refused the card")
    elif rc != 0:
        log("builder failed rc=%s" % rc); finish(rc)

DATA = "futures.json slates/nfl_live.json slates/live_games.json slates/odds_prefill.json slates/odds_prefill_st.json slates/odds_prefill_st_pregame.json slates/odds_prefill_props.json odds_moves.jsonl .odds_prev.json".split()
if CARD_HOLD:
    RES["held"] = CARD_HOLD
    RES["files"] = DATA + [COUNT_FILE]   # decide() keeps only changed ones
    RES["msg"] = "odds refresh (call %d today) - live data only, card held" % (COUNT + 1)
    RES["bump"] = True
    bump_count()
    finish(3)
py("scripts/backfill_history.py")
FULL = ["index.html", "futures.html"] + DATA + ["slates/game_routes.json", "manifest.json", "price_history.jsonl"]
FULL += sorted(glob.glob("game-*.html") + glob.glob("team-*.html") + glob.glob("hist-*.json"))
for root, dn, fn in os.walk("manifests"):
    for f in fn: FULL.append(os.path.join(root, f))
RES["files"] = FULL + [COUNT_FILE]
RES["msg"] = "odds refresh (call %d today)" % (COUNT + 1)
bump_count()
finish(0)
'''
CONVERGED = False
CUR_ORIG = {}
QUOTA_KEY = "jobs/_state/odds_quota.json"


async def aprep_refresh(env):
    for k in ("THE_ODDS_API_KEY", "POLYMARKET_API_KEY_ID", "POLYMARKET_API_SECRET"):
        os.environ[k] = str(getattr(env, k, "") or "")
    os.makedirs(ROOT + "/scripts", exist_ok=True)
    open(ROOT + "/scripts/_cf_refresh.py", "w").write(REFRESH_PORT)
    ops = os.path.expanduser("~/.rixpicks-ops")
    os.makedirs(ops, exist_ok=True)
    qp = ops + "/odds_quota.json"
    try:
        os.remove(qp)
    except OSError:
        pass
    try:
        o = await env.FEEDS.get(QUOTA_KEY)
        if o is not None:
            open(qp, "w").write(await o.text())
    except Exception:
        pass


async def apost_refresh(env):
    qp = os.path.expanduser("~/.rixpicks-ops/odds_quota.json")
    try:
        txt = open(qp).read()
        await env.FEEDS.put(QUOTA_KEY, txt)
        rem = json.loads(txt).get("last_remaining")
        o = await env.FEEDS.get("jobs/_state/odds_readings.json")
        hist = json.loads(await o.text()) if o is not None else []
        hist.append([time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), rem])
        await env.FEEDS.put("jobs/_state/odds_readings.json", json.dumps(hist[-3000:]))
    except Exception:
        pass


def decide_refresh(orig):
    if not CONVERGED:
        return [], "not converged - nothing committed"
    try:
        res = json.load(open("/tmp/_refresh_result.json"))
    except Exception:
        return [], "no result"
    files = res.get("files") or []
    price = [f for f in files if f != ".odds_refresh_count.json"]
    changed = []
    for f in dict.fromkeys(files):
        b = read(f)
        if b is not None and b != orig.get(f):
            changed.append((f, b))
    if not [c for c in changed if c[0] != ".odds_refresh_count.json"]:
        return [], "no price movement - no commit (exit %s)" % res.get("exit")
    msg = "%s [cf-jobs]" % res.get("msg")
    return changed, msg


RF_PORT = r'''# Port of record_final.yml's write job: apply graded finals, rebuild, report. Never prints keys.
import io, os, sys, json, hashlib, runpy, contextlib
RES = {"exit": 0, "applied": False, "built": False, "held": [], "log": []}
def log(s): RES["log"].append(str(s)[:300])
def done(code):
    RES["exit"] = code
    json.dump(RES, open("/tmp/_rf_result.json", "w")); sys.exit(code)
def py(script, *args, env=None):
    out, err = io.StringIO(), io.StringIO()
    old_argv, old_env = sys.argv, dict(os.environ)
    sys.argv = [script] + list(args)
    if env: os.environ.update(env)
    rc = 0
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            runpy.run_path(script, run_name="__main__")
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    except Exception as e:
        rc = 1; err.write("EXC %s\n" % type(e).__name__)
    finally:
        sys.argv = old_argv; os.environ.clear(); os.environ.update(old_env)
    return rc, out.getvalue(), err.getvalue()
WATCH = ["manifest.json", "history.json", "record_request.json", "record_done.json"]
def sig():
    h = hashlib.sha256()
    for f in WATCH:
        try: h.update(open(f, "rb").read())
        except Exception: h.update(b"-")
    return h.hexdigest()
if os.environ.get("RF_SKIP"):
    log("backoff: same queued request attempted recently - no paid re-pull"); done(0)
before = sig()
rc, o, e = py("scripts/record_final.py")
log("record_final rc=%s %s" % (rc, (o.strip().splitlines() or [""])[-1][:120]))
if rc != 0:
    RES["held"].append("record_final rc=%s" % rc); log((e.strip().splitlines() or [""])[-1][:200]); done(rc)
if sig() == before:
    log("nothing pending"); done(0)
RES["applied"] = True
rc, o, e = py("scripts/build_history.py", "history.json")
if rc != 0:
    log("build_history rc=%s" % rc); done(rc)
rc, o, e = py("scripts/_build_nocanon_v2.py", "manifest.json", "index.html", env={"RP_REFRESH": "1"})
if rc != 0:
    log("builder rc=%s" % rc); RES["held"].append("builder rc=%s" % rc); done(rc)
RES["built"] = True
done(0)
'''
RF_FILES = ["manifest.json", "history.json", "record.html", "yesterday.html", "index.html", "futures.html",
            "record_request.json", "record_done.json", "slates/api_record.json", "slates/wooder_combos.json"]


def aprep_rf(env):
    os.environ["THE_ODDS_API_KEY"] = str(getattr(env, "THE_ODDS_API_KEY", "") or "")
    os.makedirs(ROOT + "/scripts", exist_ok=True)
    open(ROOT + "/scripts/_cf_rf.py", "w").write(RF_PORT)


def decide_rf(orig):
    try:
        res = json.load(open("/tmp/_rf_result.json"))
    except Exception:
        return [], "no result"
    if res.get("exit") != 0 or not res.get("applied"):
        return [], "no commit (exit %s: %s)" % (res.get("exit"), "; ".join(res.get("log", []))[:200])
    if not res.get("built") or not CONVERGED:
        return [], "applied but build/convergence incomplete - nothing committed"
    names = list(RF_FILES)
    for dp, dn, fn in os.walk(ROOT):
        for f in fn:
            rel = os.path.relpath(os.path.join(dp, f), ROOT)
            if "/" not in rel and (rel.startswith("game-") or rel.startswith("team-")) and rel.endswith(".html"):
                names.append(rel)
    out = []
    for f in dict.fromkeys(names):
        b = read(f)
        if b is not None and b != orig.get(f):
            out.append((f, b))
    if not out:
        return [], "no change"
    return out, "Record write: graded finals applied from record_request.json (ESPN-verified, ledger-exact) [record-final] [cf-jobs]"


async def aprep_rf_async(env):
    aprep_rf(env)
    os.environ.pop("RF_SKIP", None)
    try:
        import hashlib
        rq = CUR_ORIG.get("record_request.json") or b""
        if json.loads(rq or b"{}").get("requests") or json.loads(rq or b"{}").get("kind"):
            sh = hashlib.sha256(rq).hexdigest()
            o = await env.FEEDS.get("jobs/_state/rf_attempt.json")
            st = json.loads(await o.text()) if o is not None else {}
            if st.get("sha") == sh and time.time() - st.get("ts", 0) < 1800:
                os.environ["RF_SKIP"] = "1"
            else:
                await env.FEEDS.put("jobs/_state/rf_attempt.json", json.dumps({"sha": sh, "ts": time.time()}))
    except Exception:
        pass
    for p in ("/tmp/_rf_result.json",):
        try:
            os.remove(p)
        except OSError:
            pass


JOBS = {
    "record_final": {
        "cmds": [["scripts/_cf_rf.py"]],
        "decide": decide_rf,
        "aprep": aprep_rf_async,
        "maxpass": 10,
        "hold": "enforce",
        "requires_live": True,
    },
    "odds_refresh": {
        "cmds": [["scripts/_cf_refresh.py"]],
        "decide": decide_refresh,
        "every": 15,
        "gate": lambda g: g.tm_hour >= 15 or g.tm_hour <= 6,
        "aprep": aprep_refresh,
        "apost": apost_refresh,
        "maxpass": 14,
        "hold": "enforce",
        "requires_live": True,
    },
    "predictions": {
        "cmds": [["scripts/predictions.py"]],
        "decide": decide_predictions,
        "every": 15,
        "prep": prep_predictions,
    },
    "extras_sweep": {
        "cmds": [["scripts/_cf_extras.py"]],
        "decide": decide_extras,
        "gate": lambda g: g.tm_hour in (18, 0) and 30 <= g.tm_min < 35,
        "prep": prep_extras,
    },
    "nfl_scores": {
        "cmds": [["scripts/_cf_nfl_scores.py"]],
        "decide": decide_nfl_scores,
        "gate": lambda g: (g.tm_hour >= 17 or g.tm_hour <= 4) and (g.tm_min % 15) < 5,
        "prep": prep_nfl_scores,
    },
    "nfl_rec_yards": {
        "cmds": [["scripts/nfl_rec_yards.py"]],
        "decide": decide_rec_yards,
        "gate": lambda g: g.tm_hour % 6 == 0 and 15 <= g.tm_min < 20,
    },
    "official_video": {
        "cmds": [["scripts/official_video.py"]],
        "decide": decide_official_video,
        "every": 15,
    },
    "wooder_td": {
        "cmds": [["scripts/wooder_td_feed.py", "slates/nfl_latest.json", "slates/nfl_live.json"],
                 ["scripts/futures_quotes.py", "futures.json", "--write"]],
        "decide": decide_wooder_td,
    },
}


# ---------------- GitHub commit (Git Data API, single commit, retry on ref race) ----------------
async def gh(env, method, path, body=None):
    init = {"method": method, "headers": {"Authorization": "Bearer " + str(env.GH_TOKEN), "Accept": "application/vnd.github+json", "User-Agent": "rixpicks-jobs", "Content-Type": "application/json"}}
    if body is not None:
        init["body"] = json.dumps(body)
    r = await fetch("https://api.github.com/repos/%s/%s" % (REPO, path), to_js(init, dict_converter=Object.fromEntries))
    txt = await r.text()
    try:
        return int(r.status), json.loads(txt)
    except Exception:
        return int(r.status), {"raw": txt[:200]}


async def commit_files(env, files, message):
    for attempt in range(4):
        s, ref = await gh(env, "GET", "git/ref/heads/main")
        if s != 200:
            return "ref %s" % s
        head = ref["object"]["sha"]
        s, cm = await gh(env, "GET", "git/commits/" + head)
        entries = []
        for rel, data in files:
            entries.append({"path": rel, "mode": "100644", "type": "blob", "content": data.decode("utf-8")})
        s, tr = await gh(env, "POST", "git/trees", {"base_tree": cm["tree"]["sha"], "tree": entries})
        if s != 201:
            return "tree %s %s" % (s, str(tr)[:100])
        s, nc = await gh(env, "POST", "git/commits", {"message": message, "tree": tr["sha"], "parents": [head],
                         "author": {"name": "rixpicks-cf-jobs", "email": "rixpicks-bot@users.noreply.github.com"}})
        if s != 201:
            return "commit %s" % s
        s, up = await gh(env, "PATCH", "git/refs/heads/main", {"sha": nc["sha"], "force": False})
        if s == 200:
            return "pushed " + nc["sha"][:8]
        await asyncio.sleep(1 + attempt)
    return "push-failed after retries"


async def _fetch_served(path):
    last = None
    for i in range(3):
        try:
            u = _g["SERVED_BASE"] + path
            u += ("&" if "?" in u else "?") + "cb=%d" % int(time.time() * 1000)
            r = await fetch(u, to_js({"cache": "no-store"}, dict_converter=Object.fromEntries))
            st = int(r.status)
            if st >= 500:
                last = ("net", "HTTP %s" % st)
            elif st != 200:
                return ("fail", "HTTP %s" % st)
            else:
                return ("ok", await r.text())
        except Exception as e:
            last = ("net", str(e)[:80])
        await asyncio.sleep(2)
    return last


async def _parse_via_gate(env, html):
    r = await env.GATE.fetch("https://gate/", method="POST", body=html)
    return json.loads(await r.text())


async def run_gate(env, orig):
    rep = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "fails": [], "unknown": [], "held": False}
    def chk(name, cond, impact=None):
        if not cond:
            rep["fails"].append(name)
    try:
        files = {k: orig.get(k) for k in ["slates/nfl_rec_yards.json", "index.html", "scripts/build_gh_page_v2.py", "scripts/_build_nocanon_v2.py", "index_nocanon.html"]}
        files = {k: v for k, v in files.items() if v is not None}
        restore(orig)
        os.chdir(ROOT)
        ticket_ok = "TICKET DATA OK" in run_ticket_validator()
        pr = {"n": 0, "ok": False}
        if "index.html" in files:
            pr = await _parse_via_gate(env, files["index.html"].decode("utf-8", "replace"))
        _g["local_checks"](files, chk, pr, ticket_ok)
        # served checks (structural only, as --hold)
        st, home = await _fetch_served("/")
        if st == "net":
            rep["unknown"].append("home page (%s)" % home)
        elif st == "fail":
            chk("home page serves", False)
        else:
            page = _g["rp_strip_learn"](home)
            chk("home page serves (>100KB)", len(home) > 100000)
            chk("served: combos module present", "rpCmbGo" in page)
            chk("served: feed wire present", "rpFeedWire" in page)
            chk("served: no Game-not-started text", "Game not started" not in page)
            chk("served: unknown-not-zero guard live", 'if(count==null&&(state==="in"||state==="post"))' in page)
            spr = await _parse_via_gate(env, page)
            chk("served: script blocks parse", spr.get("ok") is True)
        for path, name, fn in [("/slates/wooder_combos.json", "combos slate parses", lambda t: json.loads(t) is not None),
                               ("/ticket-feed.js", "ticket-feed.js serves", lambda t: len(t) > 5000),
                               ("/slates/past_tickets.json", "past_tickets parses", lambda t: isinstance(json.loads(t).get("entries"), list))]:
            st, t = await _fetch_served(path)
            if st == "net":
                rep["unknown"].append("%s (%s)" % (name, t))
            elif st == "fail":
                chk(name, False)
            else:
                try:
                    chk(name, bool(fn(t)))
                except Exception:
                    chk(name, False)
        # CI signal: latest completed (not cancelled) tests run on main
        try:
            code, runs = await gh(env, "GET", "actions/workflows/tests.yml/runs?branch=main&status=completed&per_page=10")
            tr = [r for r in runs.get("workflow_runs", []) if r.get("conclusion") in ("success", "failure")]
            if code == 200 and tr:
                rep["ci"] = "%s %s" % (tr[0]["conclusion"], tr[0]["head_sha"][:8])
                rep["ci_red"] = tr[0]["conclusion"] == "failure"
            else:
                rep["unknown"].append("ci status unavailable (HTTP %s, %d tests runs)" % (code, len(tr)))
        except Exception:
            rep["unknown"].append("ci status unavailable")
    except Exception:
        rep["fails"].append("GATE ERROR (fail closed): " + traceback.format_exc()[-200:])
    rep["held"] = bool(rep["fails"])
    return rep


async def run_job(env, name, orig, live):
    job = JOBS[name]
    rep = {"job": name, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    t0 = time.time()
    os.environ["TZ"] = "America/Los_Angeles"
    try:
        time.tzset()
    except Exception:
        pass
    if job.get("prep"):
        job["prep"](env)
    cache, misses = {}, []
    install_shim(cache, misses)
    if job.get("aprep"):
        await job["aprep"](env)
    global CONVERGED, CUR_ORIG
    CUR_ORIG = orig
    CONVERGED = False
    try:
        os.remove("/tmp/_refresh_result.json")
    except OSError:
        pass
    for passes in range(1, job.get("maxpass", 4) + 1):
        del misses[:]
        restore(orig)
        rep.pop("errors", None)
        run_cmds(job["cmds"], rep)
        todo = []
        seen = set()
        for k, h in misses:
            if k not in cache and k not in seen:
                seen.add(k)
                todo.append((k, h))
        if not todo:
            CONVERGED = True
            break
        await prefetch(todo[:150], cache)
    rep["converged"] = CONVERGED
    rep["passes"] = passes
    rep["urls"] = len(cache)
    if job.get("apost") and CONVERGED and live:
        await job["apost"](env)
    files, msg = job["decide"](orig)
    rep["decision"] = msg if not files else "commit"
    rep["files"] = [f for f, _ in files]
    if files:
        if live:
            rep["push"] = await commit_files(env, files, msg)
        else:
            rep["push"] = "dry-run (not live)"
    rep["s"] = round(time.time() - t0, 1)
    return rep


async def _get_json(url, headers=None):
    init = {"method": "GET", "headers": dict({"User-Agent": "Mozilla/5.0"}, **(headers or {}))}
    r = await fetch(url, to_js(init, dict_converter=Object.fromEntries))
    txt = await r.text()
    return int(r.status), txt, r


ALERT_COOLDOWN = 6 * 3600


def alert_plan(problems, st, now):
    """Which problems to alert on this tick, and the watcher state to keep.

    A problem alerts once, then again only after ALERT_COOLDOWN while it lasts. Its cooldown is kept
    when it drops out for a tick: the key and credit checks run only in the first five minutes of the
    hour and a held gate can flap, and forgetting the key on the next tick re-opened an issue every
    hour (odds credits, NIM token) or every few ticks (gate held) - 60 duplicate issues on Dec 28.
    A key is forgotten once its cooldown has run out with the problem gone."""
    alerted = dict((st or {}).get("alerted", {}))
    issues = dict((st or {}).get("issues", {}))
    new = []
    for k, msg in problems.items():
        if now - alerted.get(k, 0) > ALERT_COOLDOWN:
            new.append((k, msg))
            alerted[k] = now
    for k in list(alerted):
        if k not in problems and now - alerted[k] > ALERT_COOLDOWN:
            del alerted[k]
    return new, {"alerted": alerted, "issues": issues}


async def raise_alerts(env, new, st):
    """One GitHub issue per problem key: a repeat alert comments on that key's issue while it is open,
    and opens a new one only when there is none or it was closed."""
    issues = st.setdefault("issues", {})
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    for k, msg in new:
        try:
            num = issues.get(k)
            if num:
                s, iss = await gh(env, "GET", "issues/%d" % int(num))
                if s == 200 and iss.get("state") == "open":
                    await gh(env, "POST", "issues/%d/comments" % int(num), {"body": "Still happening at %s: %s" % (stamp, msg)})
                    continue
            s, iss = await gh(env, "POST", "issues", {"title": "[cf-watch] " + msg[:90], "body": msg + "\n\nSource: rixpicks-jobs Worker watcher (" + stamp + "). Reports: R2 jobs/*.json. While this issue is open, a repeat after 6h is a comment here, not a new issue."})
            if s == 201 and iss.get("number"):
                issues[k] = int(iss["number"])
        except Exception:
            pass


async def run_watch(env, gate, live_jobs):
    problems = {}
    if gate.get("held"):
        problems["gate-held"] = "Publish gate is HELD: %s" % "; ".join(str(x) for x in (gate.get("fails") or [])[:5])
    if gate.get("ci_red"):
        problems["ci-red"] = "CI tests are red on main (%s); enforce-mode jobs are held" % gate.get("ci")
    now = time.time()
    for name in live_jobs:
        try:
            o = await env.FEEDS.get("jobs/%s.json" % name)
            if o is None:
                continue
            rep = json.loads(await o.text())
        except Exception:
            continue
        age = now - time.mktime(time.strptime(rep.get("ts", "1970-01-01T00:00:00Z"), "%Y-%m-%dT%H:%M:%SZ")) + time.timezone * 0
        if rep.get("error"):
            problems["job-error-" + name] = "%s job raised an exception (see R2 jobs/%s.json)" % (name, name)
        elif name in ("record_final", "odds_refresh") and str(rep.get("decision", "")).startswith("no commit (exit") and "nothing" not in str(rep.get("decision")) and "backoff" not in str(rep.get("decision")) and "skip" not in str(rep.get("decision")):
            problems["job-fail-" + name] = "%s failed closed: %s" % (name, str(rep.get("decision"))[:200])
        p = str(rep.get("push", "")).lower()
        if p and ("fail" in p or "ref 4" in p or "ref 5" in p or "reject" in p):
            problems["push-" + name] = "%s could not commit: %s" % (name, p[:120])
    tm = time.gmtime()
    # rixpicks-push-sep29 lapsed on 2026-12-28 and publishing does not use it (MeshTrix row 831): no longer watched
    for pat, exp in (("ULTRIX_READ_PAT (rixpicks-ultrix-read-dec2026)", "2027-01-06"),):
        try:
            left = (time.mktime(time.strptime(exp, "%Y-%m-%d")) - now) / 86400
            if left < 10:
                problems["pat-expiry-" + pat[:12]] = "GitHub token %s expires %s (%d days). Renew it and update the Worker/Actions secret that uses it." % (pat, exp, int(left))
        except Exception:
            pass
    try:
        k0 = str(getattr(env, "THE_ODDS_API_KEY", "") or "")
        if k0 and tm.tm_min % 15 < 5:
            s0, _, r0 = await _get_json("https://api.the-odds-api.com/v4/sports?apiKey=" + k0)
            rm = r0.headers.get("x-requests-remaining")
            if s0 == 200 and rm and str(rm).isdigit():
                o = await env.FEEDS.get("jobs/_state/odds_live_readings.json")
                h = json.loads(await o.text()) if o is not None else []
                h.append([time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), int(rm), r0.headers.get("x-requests-used")])
                await env.FEEDS.put("jobs/_state/odds_live_readings.json", json.dumps(h[-3000:]))
            else:
                await env.FEEDS.put("jobs/_state/odds_live_err.json", json.dumps([s0, str(rm)]))
    except Exception:
        await env.FEEDS.put("jobs/_state/odds_live_err.json", traceback.format_exc()[-300:])
    if tm.tm_min < 5:
        key = str(getattr(env, "THE_ODDS_API_KEY", "") or "")
        if not key:
            problems["odds-key-missing"] = "THE_ODDS_API_KEY secret is missing on rixpicks-jobs"
        else:
            try:
                s, _, r = await _get_json("https://api.the-odds-api.com/v4/sports?apiKey=" + key)
                rem = r.headers.get("x-requests-remaining")
                if s != 200:
                    problems["odds-key"] = "Odds API key rejected or API down (HTTP %d)" % s
                elif rem and str(rem).isdigit() and int(rem) < 150:
                    problems["odds-credits"] = "Odds API credits low: %s remaining (pulls stop at 200)" % rem
            except Exception:
                pass
        nim = str(getattr(env, "NIM_CLIENT_TOKEN", "") or "")
        if not nim:
            problems["nim-missing"] = "NIM_CLIENT_TOKEN secret is missing on rixpicks-jobs"
        else:
            try:
                init = {"method": "POST", "headers": {"x-nim-key": nim, "User-Agent": "Mozilla/5.0"}, "body": "x"}
                r = await fetch("https://ultrix-core.itsdardanr.workers.dev/nim", to_js(init, dict_converter=Object.fromEntries))
                if int(r.status) != 400:
                    problems["nim-token"] = "NIM_CLIENT_TOKEN not accepted by ultrix-core (HTTP %d); predictions go dormant" % int(r.status)
            except Exception:
                pass
        try:
            s1, man, _ = await _get_json("https://raw.githubusercontent.com/%s/main/manifest.json" % REPO)
            s2, api, _ = await _get_json("https://api.rix-picks.com/record?hw=%d" % int(now), {"Cache-Control": "no-cache"})
            if s1 == 200 and s2 == 200:
                m, a = json.loads(man), json.loads(api)
                if "%s-%s" % (a["w"], a["l"]) != m.get("record") or "%+.2fu" % a["units"] != m.get("units_pl"):
                    problems["record-mirror"] = "public record API disagrees with the graded record (api %s-%s vs site %s)" % (a["w"], a["l"], m.get("record"))
        except Exception:
            pass
    st = {}
    try:
        o = await env.FEEDS.get("jobs/_state/watch.json")
        if o is not None:
            st = json.loads(await o.text())
    except Exception:
        st = {}
    new, st = alert_plan(problems, st, now)
    await raise_alerts(env, new, st)
    try:
        await env.FEEDS.put("jobs/_state/watch.json", json.dumps(st))
        await env.FEEDS.put("jobs/_watch.json", json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "problems": problems}))
    except Exception:
        pass
    print("watch", json.dumps(problems)[:400])


class Default(WorkerEntrypoint):
    async def scheduled(self, controller, env=None, ctx=None):
        env = self.env
        live_jobs = [j for j in str(getattr(env, "JOBS_LIVE", "")).split(",") if j]
        try:
            orig = await snapshot()
        except Exception as e:
            print("snapshot fail", e)
            return
        try:
            gate = await run_gate(env, orig)
        except Exception:
            gate = {"held": True, "fails": ["GATE ERROR (fail closed)"], "unknown": []}
        try:
            await env.FEEDS.put("jobs/_gate.json", json.dumps(gate))
        except Exception:
            pass
        print("gate", json.dumps({k: gate.get(k) for k in ("held", "fails", "unknown", "ci")})[:400])
        for name in JOBS:
            gt = JOBS[name].get("gate")
            if gt and not gt(time.gmtime()):
                continue
            if JOBS[name].get("requires_live") and name not in live_jobs:
                continue
            ev = JOBS[name].get("every")
            if ev and (time.gmtime().tm_min % ev) >= 5:
                continue
            try:
                enforce = JOBS[name].get("hold") == "enforce"
                if enforce and (gate.get("held") or gate.get("ci_red")):
                    rep = {"job": name, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                           "decision": "HELD", "gate_fails": gate.get("fails"), "ci": gate.get("ci")}
                else:
                    rep = await run_job(env, name, orig, name in live_jobs)
                    rep["gate_held"] = bool(gate.get("held"))
            except Exception:
                rep = {"job": name, "error": traceback.format_exc()[-800:]}
            try:
                await env.FEEDS.put("jobs/%s.json" % name, json.dumps(rep))
            except Exception:
                pass
            print("job", json.dumps(rep)[:700])
        try:
            await run_watch(env, gate, live_jobs)
        except Exception:
            print("watch error", traceback.format_exc()[-300:])
