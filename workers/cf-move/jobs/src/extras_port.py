# Python port of scripts/extras_pull.sh (same sports, same output). Never prints the URL or key.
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
