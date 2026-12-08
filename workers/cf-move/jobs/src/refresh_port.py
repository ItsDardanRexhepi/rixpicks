# Python port of scripts/refresh.sh (odds_refresh), same order, same gates. Never prints keys or URLs.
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
