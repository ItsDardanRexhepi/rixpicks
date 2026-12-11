# Python port of scripts/nfl_scores_confirm.sh (same gates, same output). No URL or key is ever printed.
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
