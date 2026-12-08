# gate-lite: Cloudflare port of scripts/health_gate.js --hold (structural checks, fail closed).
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
