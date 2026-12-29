#!/usr/bin/env python3
exec("import atexit\n@atexit.register\ndef _official_empty_notice():\n    from pathlib import Path\n    p=Path(globals().get('out') or '')\n    if p.name=='index.html' and p.is_file() and not globals().get('HOLD_PUBLISH'):\n        p.write_text(p.read_text().replace('No picks today','No official graded picks today'))\n")
exec("import atexit as _cards_exit\n@_cards_exit.register\ndef _cards_initial_state():\n    from pathlib import Path as _CardPath\n    _p = _CardPath(globals().get('out') or '')\n    if _p.name != 'index.html' or not _p.is_file() or globals().get('HOLD_PUBLISH'): return\n    _s = _p.read_text().replace('20261009-1', '20261108-cards-2')\n    _s = _s.replace('No NFL card today', 'Checking published NFL cards').replace('No cards today', 'Checking published cards')\n    _s = _s.replace('NFL cards post on game day when the games pass our system.', 'Published screenshot cards appear below; the official graded record is separate.')\n    _rule = '<style>#st-nfl:has(#rixNflShots .rx-card) #rpNflPicks .nx-offday{display:none!important}</style>'\n    if _rule not in _s: _s = _s.replace('<head>', '<head>' + _rule, 1)\n    _p.write_text(_s)\n\n")
"""Generate a self-contained index.html ('RixPicks picks page) for GitHub Pages from a manifest JSON.
Usage: build_gh_page.py manifest.json [outfile]
Manifest: {date_label, status_note, record, updated, picks:[{num,name,sub,odds,best_book,side,game:{away,home}|null,espn_league,[line],[pick_line]}], parlay:{legs:[...],note}|null}
A spread's line is the HOME spread (graded so); optional pick_line is the same line from the picked side, checked, never shown.
A card with a pick on or against a Las Vegas team, or units off the J-096 ladder, is held (exit 3): owner ruling 2026-10-02 (4).
Only its numeric bars can be waived, for logged picks (name, eid, units) played on one date with the disclosure in card_note, by a logged owner suspension (slates/owner_rule_suspensions.jsonl).
DESIGN LOCKED (user, Sep 24 10:50 PM): this template IS the app design system. Daily builds change picks
content only - never layout, chip styling, terminology logic. Bump RP_DESIGN only on an approved design change.
Chips resolved from /tmp/odds_prefill.json (+ _sp) when present; NO chips render without a game-level link.
Branding: 'RixPicks only. No personal identifiers, ever.
"""
import json,sys,html,re,os,math

exec('\n# Keep active-view expiry in every generated Home page, without editing any ledger.\nimport atexit\n@atexit.register\ndef _active_day_loader():\n    if not globals().get(\'out\') or globals().get(\'HOLD_PUBLISH\'): return\n    try:\n        from pathlib import Path\n        path=Path(out)\n        if path.name!=\'index.html\' or not path.is_file(): return\n        s=path.read_text()\n        if \'active-day.js?\' not in s and \'id="rpDing"\' in s:\n            path.write_text(s.replace(\'<head>\',\'<head>\\n<script src="active-day.js?v=20261213-3"></script>\',1))\n    except Exception as e:\n        print(\'Active day loader failed: \'+str(e),file=sys.stderr)\n        raise\n\n')

# Publish hygiene: shipped pages never carry internal session narration, directive
# provenance, or personal attributions. Functional comments stay; narration goes.
import re as _re_scrub
_SCRUB_PAT=_re_scrub.compile(r"(his\b|her\b|\buser\b|\bmain\b|swarm|swamp|tester|inspector|sentinel|matrix|batch ?\d|round-?\d|doctrine|ux bar|verbatim|approved|regression gate|9/2[0-9]|sep ?2[0-9]|u-disp|j-10\d|core-kill|re-audit|swamp catch|his rule|order)",_re_scrub.I)
def _scrub_comment(c):
    return '' if _SCRUB_PAT.search(c) else c
def scrub_shipped(html_out):
    html_out=_re_scrub.sub(r"/\*[\s\S]*?\*/",lambda m:_scrub_comment(m.group(0)) or '/* */',html_out)
    html_out=_re_scrub.sub(r"(?<![:>'\"/])//[^\n]*",lambda m:_scrub_comment(m.group(0)),html_out)
    html_out=_re_scrub.sub(r"<!--[\s\S]*?-->",lambda m:_scrub_comment(m.group(0)),html_out)
    return html_out

def _urf(decision,scores,action,why):
    # Matrix outcome_truth/urf.py doctrine (Sep 26 inspection): every deploy-affecting build choice
    # emits one auditable fixed-order decision line (C,F,R,U,V,CE + T). Log lives in build output,
    # not just chat. Scores are 0-3; T = time sensitivity.
    print(f"URF Decision: {decision} - {scores} | {action}: {why}", file=sys.stderr)

# Feed arbiter transport (main Sep 26 2:44:52): registry + arbiter module are build inputs with a
# SINGLE writer; the build fails loudly if they are missing or the version stamp drifts.
try:
    _ARB_SRC=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','feed_arbiter.js')).read()
    _REG=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','feed_registry.json')))
except Exception as _e:
    print(f"BUILD FAILED: feed arbiter/registry unreadable ({_e}) - fail loud, never bake a guess", file=sys.stderr)
    sys.exit(4)
if str(_REG.get('version'))!='1.8':
    _urf("ABORT","C=3 F=0 R=3 U=2 V=2 CE=0 T=med","registry stamp drift",f"registry version {_REG.get('version')} != 1.8 - refusing to bake stale clock config")
    sys.exit(4)
_CLG=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','config_leagues.json')))['leagues']
_RP_SPORT_CLOCK={}
for _lk,_lv in _CLG.items():
    _sc=(_REG.get('sport_clock') or {}).get(_lk)
    if _sc and _lv.get('espn'):
        _RP_SPORT_CLOCK[_lv['espn']]={'period_seconds':_sc['period_seconds'],'counts_down':_sc['counts_down']}
# registry-clocked leagues with no config_leagues entry still bake their clock (tester hold Sep 26:
# FIFA_WC/EPL count-up cfgs were silently dropped - the registry is the source of truth, all 10 ride)
for _lk,_esp in [('FIFA_WC','soccer/fifa.world'),('EPL','soccer/eng.1')]:
    _sc=(_REG.get('sport_clock') or {}).get(_lk)
    if _sc:
        _RP_SPORT_CLOCK.setdefault(_esp,{'period_seconds':_sc['period_seconds'],'counts_down':_sc['counts_down']})
ARB_INJECT=_ARB_SRC+'\nvar RP_SPORT_CLOCK='+json.dumps(_RP_SPORT_CLOCK,separators=(',',':'))+';\n' 

_V2=os.environ.get('RP_V2')!='0'  # v2 dark shell is the default build. RP_V2=0 reproduces v1.2.0 exactly (escape hatch).
RP_DESIGN='2.0.0' if _V2 else '1.2.0'  # locked design system version - bump only on user-approved design change. v1.1.0 (user, Sep 25 12:35 AM): match visitor system appearance - light (default, unchanged) + dark via prefers-color-scheme. v1.2.0 (user, Sep 25 8:46 AM): current page shape approved as THE standing daily template - header without FINAL line, tap-any-book intro, per-pick chips + units, combo section, record + unit line, minimal footer (reference commit fbec1c1). Every morning build reproduces this exact shape; changes only on his explicit instruction.

def _pt_date(iso):
    # Sep 26 builder fix: real America/Los_Angeles conversion - a hard-coded UTC-7 is wrong in PST.
    # A zoneless timestamp is read as UTC, the builder's one convention for a naive commence (the ledger carryover
    # check, _eid_resolve's time match), never in the machine's own zone (astimezone() on a naive datetime does
    # that), so a card dates the same on a Pacific laptop and a UTC runner. Every caller gets a date for it: the
    # eid check, the card date behind the shipped-ledger pin, game rooms and pages, team pages. '' only when the
    # timestamp cannot be read.
    try:
        import datetime as _dt
        from zoneinfo import ZoneInfo
        t=_dt.datetime.fromisoformat((iso or '').replace('Z','+00:00'))
        if t.tzinfo is None or t.utcoffset() is None: t=t.replace(tzinfo=_dt.timezone.utc)
        return t.astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
    except Exception: return ''
def _pt_today():
    # C-2: THE builder's "today" - the America/Los_Angeles calendar date (ISO string), never the machine's own date.
    # A UTC runner after 17:00 PT is already on tomorrow by its own clock, and the card-lock gate below compares
    # the card's Pacific date with this one; every other "today" in the builder is read in the same zone.
    import datetime as _dt
    from zoneinfo import ZoneInfo
    return _dt.datetime.now(ZoneInfo('America/Los_Angeles')).date().isoformat()
def _pt_day(iso):
    # The owner-suspension date binding (_owner_waivers) only, stricter than _pt_date: the Pacific calendar date
    # (datetime.date) of a timestamp that carries an explicit UTC offset ('Z' or +hh:mm), else None - a waiver
    # never guesses a zone, so a zoneless commence binds to no date and is held.
    try:
        import datetime as _dt
        t=_dt.datetime.fromisoformat((iso or '').replace('Z','+00:00'))
        if t.tzinfo is None or t.utcoffset() is None: return None
        d=_pt_date(iso)
        return _dt.date.fromisoformat(d) if d else None
    except Exception: return None

man=json.load(open(sys.argv[1]))
# --- pick-content hash gate (permanent): price ship conditions gate pick CONTENT only.
# manifest carries pick_content_hash = sha256 over the FULL canonical pick object (see exclusion
# list in _pick_content_hash). Any real content change forces the full gate.
# same hash as last shipped (shipped_pick_hash.txt) = display-only rebuild = conditions skipped.
# A manifest display_only flag is NEVER honored: absence of the shipped hash takes the normal
# publish path with full condition eval - only a hash match can skip it.
import hashlib as _hl
def _pick_content_hash(m, legacy=False):
    # Full-object hashing (hunter reject 3): hash the canonical FULL pick object so any content
    # field - current or future - is covered automatically. EXCLUSION LIST (volatile/non-content
    # operational fields, audit before extending): num (build-assigned display order), result and
    # _final (post-settlement grading state, not pick content), polycents (live Polymarket price
    # snapshot), kalshi.cents (live Kalshi ask snapshot - the gate re-checks it live anyway),
    # card_ts (first-lock provenance - excluded per main Sep 27 10:04 ruling; its stability is
    # guarded by the dedicated ledger-equality assertion in build_manifest.py, not by this hash).
    _EXCL_TOP={'num','result','_final','polycents','card_ts','line_shop','books','books_sp','prop_books'}
    # line_shop/books/books_sp/prop_books (Sep 29 line-shop seam, main's call): live pricing SNAPSHOTS,
    # not pick content - price-only regens stay display-only rebuilds (same doctrine as card_ts).
    def _canon(p):
        c={k:v for k,v in p.items() if k not in _EXCL_TOP}
        if isinstance(c.get('kalshi'),dict):
            c['kalshi']={k:v for k,v in c['kalshi'].items() if k!='cents'}
        # polymarket.cents / polymarket_us.cents are the feed's per-refresh price snapshots (same class
        # as kalshi.cents and the dkp cents): a price tick must never move the card identity. The market
        # url and verified flag stay - a new or dropped arm is a content change. legacy=True is the
        # canonicalization before this exclusion, so manifests stamped under it still verify.
        if not legacy:
            for _pk in ('polymarket','polymarket_us'):
                if isinstance(c.get(_pk),dict):
                    c[_pk]={k:v for k,v in c[_pk].items() if k!='cents'}
        # d03ba56 contract: dkp harvest snapshots are volatile like kalshi.cents - prices/harvest
        # metadata excluded; the market URL stays (a new arm = content change = full gate).
        c.pop('dkp_note',None)
        if isinstance(c.get('dkp'),dict):
            c['dkp']={k:v for k,v in c['dkp'].items() if k not in ('team_cents','home_cents','away_cents','derived','harvested')}
            if not c['dkp']: c.pop('dkp')
        return c
    rows=sorted(json.dumps(_canon(p),sort_keys=True) for p in m.get('picks',[]))
    return _hl.sha256('\n'.join(rows).encode()).hexdigest()
_PC_HASH=_pick_content_hash(man)
_DECLARED_HASH=man.get('pick_content_hash')
if man.get('built_by')!='build_manifest' or not _DECLARED_HASH or _DECLARED_HASH not in (_PC_HASH,_pick_content_hash(man,legacy=True)):
    print('BUILD FAILED: manifest not built by build_manifest' if man.get('built_by')!='build_manifest' or not _DECLARED_HASH else f'BUILD FAILED: manifest pick_content_hash {_DECLARED_HASH[:12]}... != computed {_PC_HASH[:12]}... - manifest integrity', file=sys.stderr)
    sys.exit(3)
_HASHF=os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])),'shipped_pick_hash.txt')
_LAST_HASH=''
if os.path.exists(_HASHF):
    try: _LAST_HASH=open(_HASHF).read().strip()
    except Exception: _LAST_HASH=''
_DISPLAY_ONLY=bool(_LAST_HASH and _LAST_HASH==_PC_HASH)
if man.get('display_only') is True and not _LAST_HASH:
    print('manifest display_only flag IGNORED: no shipped pick-content hash on record - full condition eval', file=sys.stderr)
if _DISPLAY_ONLY:
    print(f'DISPLAY-ONLY BUILD (pick-content hash {_PC_HASH[:12]} matches last shipped): price ship conditions skipped', file=sys.stderr)
# Sep 26 live regression (hunter 7:25 AM): an hourly odds refresh rebuilt record/units from a stale
# manifest and clobbered the tracker-canonical live values. Refresh builds (RP_REFRESH=1) INHERIT
# record/units from the live page being rebuilt; only an approved publish (RP_PUBLISH=1) may move
# them, from a manifest staged off the tracker at ship time.
if os.environ.get('RP_REFRESH')=='1':
    # Main ruling Sep 27 2:32 PM (option a, one-record-one-source): refresh builds take record/units
    # from the MANIFEST as loaded - never from the live page. The page's baked rpRec attributes went
    # stale (13-6/+3.89u) and every pin re-poisoned the next build, flashing the wrong record on
    # first paint while hydration showed the right one. Manifest is canonical post-fc312355.
    # Fail CLOSED: a refresh whose manifest lacks record/units aborts loudly with NO write.
    if not man.get('record') or not man.get('units_pl'):
        print('REFRESH ABORTED: manifest.json missing record/units - no write, no push', file=sys.stderr)
        sys.exit(5)
    print(f"REFRESH SOURCE: record {man['record']} / units {man['units_pl']} from manifest.json (canonical)", file=sys.stderr)
def _rawurl(u):
    # Sep 26 builder fix: links can arrive HTML-escaped (past builds escaped into storage);
    # storage is RAW, escaping happens once at render. Loop because some stored links are double-escaped.
    if not u: return u
    prev=None; cur=str(u)
    for _ in range(3):
        if cur==prev: break
        prev=cur; cur=html.unescape(cur)
    return cur
def _sanitize_man(man):
    # Chaos-drill hardening (Sep 26): a present-but-null section or leg must never crash the build -
    # null coerces to empty at ingestion, the card ships with what IS verified (degraded mode).
    if not isinstance(man.get('picks'),list): man['picks']=[]
    man['picks']=[p for p in man['picks'] if isinstance(p,dict)]
    for p in man['picks']:
        for sect in ('game','kalshi','dkp','fdp','polymarket','polymarket_us'):
            if p.get(sect) is None: p[sect]={}
    if man.get('parlay') is None: man['parlay']={}
    pl=man.get('parlay') or {}
    for sect in ('kalshi_legs','poly_legs'):
        if not isinstance(pl.get(sect),list): pl[sect]=[]
        pl[sect]=[l for l in pl[sect] if isinstance(l,dict)]
    if not isinstance(pl.get('routes'),dict): pl['routes']={}
    for p in man.get('picks',[]):
        for sect in ('kalshi','dkp','fdp','polymarket','polymarket_us'):
            if isinstance(p.get(sect),dict) and p[sect].get('url'): p[sect]['url']=_rawurl(p[sect]['url'])
    pl=man.get('parlay') or {}
    for sect in ('kalshi_legs','poly_legs'):
        for l in (pl.get(sect) or []):
            if isinstance(l,dict) and l.get('url'): l['url']=_rawurl(l['url'])
    for r in (pl.get('routes') or {}).values():
        if isinstance(r,dict) and r.get('link'): r['link']=_rawurl(r['link'])
_sanitize_man(man)
# --- standing-rules card hold (owner ruling 2026-10-02 (4): "NO - an owner-approved card cannot break a standing
# rule. Vegas rule, ladder sizes, all of it: hard gates, no exceptions."). build_manifest.py refuses such a card,
# but a manifest.json can land another way, and every build path (publish.yml, refresh.sh, record_final.yml)
# builds whatever card has landed. So the CURRENT card (this manifest) is held - exit 3, refresh.sh's CARD HOLD,
# nothing written - when a pick is on or against a Las Vegas team, its units are not exactly a rung of the ladder
# (owner 2026-10-13: 5u-10u, band = the card ask, floor = the edge after fees), or it
# breaks a numeric standing bar (owner rulings 2026-10-02 (1), (2), (4)): card ask >= 85c, card ask under the 60c
# band, gross or net under the floor of its band (2c in the 60c band, 1c from 70c up), units over the ladder rung
# its ask and edge clear, a card_american that is not the best ask of its
# recorded venues, or a parlay over length or short of the 2c/2c bar. The fair is read from each pick's "model X"
# sub (build_manifest's own shape) or its best_ask block; unreadable fair/card price holds fail closed. The Vegas rule is the contract block below, the same block
# build_manifest.vegas_hit runs: a league's Vegas nickname, home city or abbreviation as whole words anywhere in a
# team or pick name (Raiders NFL, Golden Knights NHL, Aces WNBA, Athletics/A's MLB), 'Las Vegas', 'Vegas' or UNLV in
# any league, only a named non-Vegas team let through, no teams in the individual sports. A spread pick's name and an optional pick_line must agree with its stored line read from the
# picked side (_pick_line_holds), and every best_ask quote of a spread, total or prop names that same line (one line,
# one market: _best_ask_line_holds). An earlier card's manifests/ snapshot, rebuilt below for its game pages, is not
# gated. The one exception is logged, narrow and numeric-only: see the owner suspension below.
# >>> vegas-rule contract copy (build_manifest.py and both page-builder twins carry this block byte for byte;
# scripts/test_vegas_rule_exact.py checks the copies and runs one case table through each)
# Owner rule L-VEGAS-GATE-001 (Sep 25): "never gamble on or against any Vegas teams ever" and "Exclude A's going
# forward from today too". A pick is out when any of its strings - game.away, game.home or the pick name, each
# read case-, space- and punctuation-blind - carries as whole words, anywhere in it:
#  - 'Las Vegas', 'Vegas' or 'UNLV': a team named for Las Vegas, or UNLV, is a Vegas team in every team league;
#  - or one of its league's Vegas words in _VEGAS_WORDS: the nickname (Raiders NFL, Golden Knights NHL, Aces WNBA,
#    Athletics/A's MLB), a home city the team has played under, or an abbreviation. A Vegas word counts only in its
#    own league: 'LV' is the Raiders in the NFL and the Aces in the WNBA, nothing in the NBA, and the Wright State
#    Raiders in college basketball are no Vegas team.
# Anywhere means anywhere: 'Raiders 1H +3.5', "A's F5 ML", 'Brock Bowers (LV) over 4.5 receptions', "Sacramento
# A's" and 'Golden Knights (VGK)' all count. The one way out is by name: each non-Vegas team in _VEGAS_NOT (Texas
# Tech Red Raiders, Evansville Purple Aces, UCF Golden Knights, ...) is blanked out of a string before it is read,
# so that team filed under the nickname's league builds, while any other Vegas word in the same string still holds
# the pick. Nothing else ever narrows the rule. An entry there is a whole multi-word team name, never a Vegas word
# on its own, and never carries 'Vegas', 'Las Vegas' or 'UNLV'.
# The individual sports (racing, golf, tennis, MMA, boxing) have no teams: a NASCAR race at Las Vegas Motor
# Speedway is no Vegas team. The league is read case- and space-blind ('Hockey/NHL ' is the NHL).
_VEGAS_WORDS = {
    'football/nfl': ('raiders', 'oakland', 'lv'),
    'hockey/nhl': ('golden knights', 'vgk'),
    'basketball/wnba': ('aces', 'lv', 'lva'),
    'baseball/mlb': ('athletics', "a's", 'oakland', 'sacramento', 'ath', 'oak'),
}
_VEGAS_CITY = ('las vegas', 'vegas', 'unlv')
_VEGAS_NOT = ('red raiders', 'colgate raiders', 'wright state raiders', 'purple aces', 'ucf golden knights',
              'clarkson golden knights')
_VEGAS_NO_TEAMS = ('racing', 'golf', 'tennis', 'mma', 'boxing')


def _vg_words(s):
    """' <words> ': lower-cased, each run of characters other than a-z, 0-9 and the apostrophe one space."""
    return ' ' + re.sub(r"[^a-z0-9']+", ' ', str(s or '').lower().replace('\u2019', "'")) + ' '


def vegas_hit_fields(league, fields):
    """'<field> <value>' for the first (field, value) that puts a Las Vegas team on this pick, else None."""
    lg = str(league or '').strip().lower()
    if lg.split('/')[0] in _VEGAS_NO_TEAMS:
        return None
    for f, v in fields:
        w = _vg_words(v)
        for n in _VEGAS_NOT:
            while f' {n} ' in w:
                w = w.replace(f' {n} ', ' ')
        if any(f' {n} ' in w for n in _VEGAS_CITY + _VEGAS_WORDS.get(lg, ())):
            return f'{f} {v!r}'
    return None
# <<< vegas-rule contract copy
# >>> fights venue rule (RixPicksSystem engine/daily/bars.py VEGAS_VENUE / vegas_hit, the one definition; both
# page-builder twins carry this copy byte for byte and scripts/test_bout_venue_rule.py checks the copies agree)
# A bout (MMA, boxing) has no teams for the team rule to catch, so its VENUE is read: the name and the address
# (venue, venue_city, venue_state, venue_country). A Las Vegas venue is barred - the Apex included - and so is a
# bout whose venue is not given: it cannot be shown not to be in Las Vegas. The city answers for any venue however
# it is named; the named venues are the floor for a feed that gives a name and no address.
_VEGAS_VENUE = re.compile(r'\b(?:las\s+vegas|vegas|apex|t-?mobile\s+arena|allegiant\s+stadium|'
                          r'mgm\s+grand|michelob\s+ultra\s+arena|mandalay\s+bay|thomas\s*(?:&|and)\s*mack|'
                          r'orleans\s+arena|resorts\s+world|sphere|virgin\s+hotels)\b', re.I)
_VENUE_KEYS = ('venue', 'venue_city', 'venue_state', 'venue_country')


def bout_venue_problem(league, where):
    """Why a bout (mma/*, boxing) may not be carded at this venue ({venue, venue_city, ...}), else None."""
    if str(league or '').strip().lower().split('/')[0] not in ('mma', 'boxing'):
        return None
    text = ' / '.join(str(where.get(k)).strip() for k in _VENUE_KEYS if str(where.get(k) or '').strip())
    if not text:
        return ('the venue of this bout is not given (venue, venue_city) - a fight whose venue cannot be read cannot '
                'be shown not to be in Las Vegas')
    if _VEGAS_VENUE.search(text):
        return f'venue {text!r} is in Las Vegas (a fight at a Las Vegas venue is barred, the Apex included)'
    return None
# <<< fights venue rule
_UNIT_LADDER=('5u','6u','7u','8u','9u','10u')  # THE LADDER (owner 2026-10-13): no 15u, no 100u
# numeric bars, mirroring build_manifest.py (bar_problems / j096_rung); the page builder re-checks them
# from the manifest's own fields because a sub-bar card.json can land outside build_manifest.
_ASK_CUT_C=85.0
# THE LADDER (owner 2026-10-13; RixPicksSystem engine/ladder.py is the one definition, build_manifest.py LADDER mirrors it):
# (units, band_c, floor_c) lowest first. Band = the card ask the pick is bought at; floor = the edge after fees, gross and net.
_LADDER=((5,60,2),(6,60,3),(7,70,1),(8,70,2),(9,70,3),(10,80,3))
_BAND_MIN_C=60
_RUNG_BF={u:(b,f) for u,b,f in _LADDER}
_RUNG_INT={'5u':5,'6u':6,'7u':7,'8u':8,'9u':9,'10u':10}
_POLY_US_PRICED=False  # 9/27 P1 (main 8:31): .com-gamma quotes never label .us-linked POLY chips (Bengals -150 vs .us -163 class). Flip True ONLY when analysis ships verified .us-sourced quotes; until then POLY chips are destination-only and excluded from best-line.  # add entries ONLY after verifying the .us slug live; verified 9/27: nyl->ny
_EXCH_VENUES={'kalshi','poly','polymarket'}
def _rnum(v):
    return float(v) if isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) else None
def _kfee_c(c):
    # the Kalshi taker fee AS CHARGED, rounded UP to the whole cent (RixPicksSystem engine/daily/price.kalshi_fee_c, build_manifest.kalshi_fee_c)
    a=c/100.0; return float(math.ceil(0.07*a*(1-a)*100))
def _cost_from_american(am):
    am=_rnum(am)
    if am is None: return None
    if am<=-101: return 100.0*(-am)/(-am+100)
    if am>=100: return 100.0*100/(am+100)
    return None
def _as_american(p):
    am=_rnum(p.get('card_american'))
    if am is not None: return int(am)
    mo=re.fullmatch(r"\s*([+-]?\d+)\s*",str(p.get('odds') or ''))
    return int(mo.group(1)) if mo else None
def _fair_of(p):
    # the typed full-precision fair (build_manifest and the engine's landing write fair_c): the sub-line's 'model X'
    # is rounded to 0.1c and could clear a rung build_manifest refused, or hold one it passed (hardening H-13).
    # A card from before fair_c existed is read the old way, so a live card never goes unreadable on deploy.
    fc=_rnum(p.get('fair_c'))
    if fc is not None:
        return fc if 0<fc<100 else None
    mo=re.search(r"model\s+([0-9]+(?:\.[0-9]+)?)",str(p.get('sub') or ''))
    if mo:
        value=float(mo.group(1))
        return value if math.isfinite(value) else None
    ba=p.get('best_ask')
    if isinstance(ba,dict):
        cost,gross=_rnum(ba.get('cost_c')),_rnum(ba.get('gross_c'))
        if cost is not None and gross is not None:
            total=cost+gross
            return round(total,4) if math.isfinite(total) else None
    return None
def _card_cost_of(p):
    ba=p.get('best_ask')
    if isinstance(ba,dict):
        c=_rnum(ba.get('cost_c'))
        if c is not None: return c
    return _cost_from_american(_as_american(p))
def _has_kalshi_market(p):
    kb=p.get('kalshi')
    return (isinstance(kb,dict) and isinstance(kb.get('ticker'),str)
            and bool(re.fullmatch(r'[A-Z0-9][A-Z0-9._]*(?:-[A-Z0-9._]+)+',kb['ticker'].strip().upper()))
            and kb.get('side') in ('yes','no'))
def _is_kalshi_priced(p):
    ba=p.get('best_ask')
    if isinstance(ba,dict): return str(ba.get('venue') or '').strip().lower()=='kalshi'
    return True  # legacy / no best_ask: the card price is the Kalshi ask
def _venue_cost(venue,price):
    v=str(venue or '').strip().lower()
    if v in _EXCH_VENUES:
        c=_rnum(price); return c if c is not None and 1<=c<=99 else None
    return _cost_from_american(price)
def _band_of(ask):
    hit=None
    for _u,b,_f in _LADDER:
        if round(ask,6)>=b: hit=b
    return hit
def _floor_for(ask):
    fl=[f for _u,b,f in _LADDER if round(ask,6)>=b]
    return float(min(fl)) if fl else float(_LADDER[0][2])
def _ladder_rung(ask,gross,net):
    best=0
    for u,b,f in _LADDER:
        if round(ask,6)>=b and round(gross,6)>=f and round(net,6)>=f: best=u
    return best
def _rung_at_most(mx,ask,gross,net):
    best=0
    for u,b,f in _LADDER:
        if u<=mx and round(ask,6)>=b and round(gross,6)>=f and round(net,6)>=f: best=u
    return best
def _final_rung(ask,gross,net,frag,tennis):
    # build_manifest.bar_problems' own reading (RixPicksSystem engine/ladder._final_rung): 0 = no rung
    if frag is not None and frag>=3: return 0
    r=_ladder_rung(ask,gross,net)
    if r and frag==2 and r>_LADDER[0][0]: r=_rung_at_most(r-1,ask,gross,net)
    if r and tennis and r>5: r=_rung_at_most(5,ask,gross,net)
    return r
def _ladder_words(p):
    # '<N>u · <band>c band · <floor>c floor' beside the units (owner 2026-10-13); a legacy pick with no rung prints its units alone
    u=_RUNG_INT.get(p.get('units'))
    if u is None: return html.escape(p.get('units',''))
    b,f=_RUNG_BF[u]
    return html.escape(f'{u}u \u00b7 {b}c band \u00b7 {f}c floor')
def _pick_mclass(p):
    # One market class per pick, used by chips, the pick row and the client verdict.
    # build_manifest.py writes market_class (ml|spread|total|prop); legacy hand manifests mark a
    # spread with market:'spread' and a total only by its over/under side.
    mc=str(p.get('market_class') or '').lower()
    if mc in ('ml','spread','total','prop'): return mc
    if p.get('market')=='spread': return 'spread'
    if p.get('market')=='total': return 'total'
    if p.get('player') or p.get('market'): return 'prop' if p.get('side') in ('over','under') else 'ml'
    if p.get('side') in ('over','under'): return 'total'
    return 'ml'
def _line_num(v):
    # a line as a finite number (a numeric string reads as the page reads it), else None; a bool is no line
    if isinstance(v,bool): return None
    try: f=float(v)
    except (TypeError,ValueError): return None
    return f if f==f and abs(f)!=float('inf') else None
# --- pick_line (optional manifest field) and the spread pick name. LINE CONVENTION, unchanged and graded as is: a
# spread pick's 'line' is the HOME spread whichever side is picked (build_manifest, st_card_candidates.adapt_alt,
# finals_watch, record_final.score_result: diff = home + line - away, home covers when diff > 0), so the away
# pick 'Flyers +1.5' is stored line -1.5 and the home pick 'Lightning -1.5' line -1.5; a total's (and a prop's)
# 'line' is the number itself. pick_line is that line read from the PICKED side: spread away -> -line, spread
# home -> line, total/prop -> line. It is optional, never graded and never rendered (the page already reads the
# picked side's number through _pick_line); when present it must equal that derived value. A spread pick whose
# name ends in its line ('Flyers +1.5', read by _name_line, the page's own fallback reader) must name the picked
# side's line. A pick_line that is not a number, sits on a moneyline, or has no numeric line (or a spread side
# other than home/away) to check against is held too. These holds are integrity checks, never suspendable.
# _name_line: the line a pick name ends in, as written ('Flyers +1.5' -> '+1.5'), else None. A typographic
# minus or plus (U+2212, U+2012, U+2013, U+FE62/3, U+FF0B/D) reads as '-' or '+'; one trailing American price
# ('-110', '(+105)', '@ -120': a signed whole number of three or more digits, never a spread) is not the line; and a
# digit glued to a letter or a decimal point is no number, so 'Yankees -0.5 F5', 'Celtics -2.5 Q1' and
# 'Flyers +1.5 P1' end in no line and are not read as 5 or 1. A name that ends in no line is not checked.
def _name_line(name):
    # self-contained (fixtures lift it out by AST beside _pick_line)
    s=str(name or '').translate({0x2212:'-',0x2012:'-',0x2013:'-',0xfe63:'-',0xff0d:'-',0xfe62:'+',0xff0b:'+'})
    s=re.sub(r'\s*\(?\s*@?\s*[+-]\d{3,}\s*\)?\s*$','',s,count=1)
    mo=re.search(r'(?:(?<![\d.])([+-])|(?<![\w.+-]))(\d+(?:\.\d+)?)\s*$',s)
    return (mo.group(1) or '')+mo.group(2) if mo else None
def _pick_line_holds(p):
    out=[]
    mc,side,ln=_pick_mclass(p),p.get('side'),_line_num(p.get('line'))
    der=None
    if ln is not None and mc=='spread' and side in ('home','away'): der=(0.0-ln) if side=='away' else ln
    elif ln is not None and mc in ('total','prop'): der=ln
    if p.get('pick_line') is not None:
        pl=p['pick_line']
        if isinstance(pl,bool) or not isinstance(pl,(int,float)) or _line_num(pl) is None:
            out.append(('pick_line',f"pick_line {pl!r} is not a number"))
        elif mc=='ml':
            out.append(('pick_line',f"pick_line {pl:+g} on a moneyline pick (a moneyline has no line)"))
        elif der is None:
            out.append(('pick_line',f"pick_line {pl:+g} has no {mc} line to check against (line {p.get('line')!r}, side {side!r})"))
        elif abs(pl-der)>1e-9:
            out.append(('pick_line',(f"pick_line {pl:+g} is not the {side} side's line {der:+g} (line {ln:+g} is the home spread)"
                                     if mc=='spread' else f"pick_line {pl:+g} is not its {mc} line {der:g}")))
    if mc=='spread' and der is not None:
        nl=_name_line(p.get('name'))
        if nl is not None and abs(float(nl)-der)>1e-9:
            out.append(('spread_name',f"name says {nl} but the {side} side's line is {der:+g} (line {ln:+g} is the home spread)"))
    return out
# --- one line, one market (build_manifest.quote_line_problem, re-read here from the manifest's own best_ask). A venue's
# quote prices one line: Kalshi lists half-point rungs and a book posts whole numbers with a push, so a book's -3 is
# another market than Kalshi's 2.5 rung and can never be its best ask. On a spread, total or prop pick every quote in
# best_ask (the block itself and each compared entry) from a venue other than Kalshi names its line, read from the
# picked side as pick_line is ('Falcons +2.5' quotes +2.5, 'Under 54.5' quotes 54.5), and it must be the pick's own;
# a quote on a moneyline names none. Kalshi's quote is the kalshi block's own market, so it names a line only
# optionally, and then the same one. An integrity check like the spread-name hold: never suspendable.
def _best_ask_line_holds(p):
    ba=p.get('best_ask')
    if not isinstance(ba,dict): return []
    mc,side,ln=_pick_mclass(p),p.get('side'),_line_num(p.get('line'))
    own=None
    if ln is not None and mc=='spread' and side in ('home','away'): own=(0.0-ln) if side=='away' else ln
    elif ln is not None and mc in ('total','prop'): own=ln
    fmt=(lambda x:f'{x:+g}') if mc=='spread' else (lambda x:f'{x:g}')
    comp=ba.get('compared') if isinstance(ba.get('compared'),list) else []
    out=[]
    for where,q in [('best_ask',ba)]+[(f'best_ask.compared[{i}]',q) for i,q in enumerate(comp)]:
        if not isinstance(q,dict): continue
        v=str(q.get('venue') or '').strip().lower()
        if mc not in ('spread','total','prop'):
            if q.get('line') is not None:
                out.append(('best_ask_line',f"{where}: a {v} quote at line {q['line']!r} is another market than a moneyline"))
            continue
        if q.get('line') is None:
            if v!='kalshi':
                out.append(('best_ask_line',f"{where}: a {v} quote on a {mc} pick names no line - only the pick's own line is its market (a book's -3 is never the best ask of Kalshi's 2.5 rung)"))
            continue
        ql=_line_num(q['line'])
        if ql is None:
            out.append(('best_ask_line',f"{where}: {v} line {q['line']!r} is not a number"))
        elif own is None:
            out.append(('best_ask_line',f"{where}: the pick's own line cannot be read (line {p.get('line')!r}, side {side!r}) to bind a {v} quote at {fmt(ql)}"))
        elif abs(ql-own)>1e-9:
            out.append(('best_ask_line',f"{where}: a {v} quote at line {fmt(ql)} is another market than the pick's own {fmt(own)} - a book's -3 is never the best ask of Kalshi's 2.5 rung"))
    return out
def _standing_rule_holds(m):
    out=[]
    picks=[p for p in (m.get('picks') or []) if isinstance(p,dict)]
    for i,p in enumerate(picks,1):
        who=f"pick {i} {p.get('name')!r}"
        g=p.get('game') if isinstance(p.get('game'),dict) else {}
        _vh=vegas_hit_fields(p.get('espn_league'),(('name',p.get('name')),('away',g.get('away')),('home',g.get('home'))))
        if _vh: out.append((p.get('name'),'vegas',f"{who}: Las Vegas team ({_vh}) - never on or against a Vegas team"))
        _bv=bout_venue_problem(p.get('espn_league'),g)
        if _bv: out.append((p.get('name'),'vegas_venue',f"{who}: Las Vegas rule, fights: {_bv}"))
        for _k,_why in _pick_line_holds(p): out.append((p.get('name'),_k,f"{who}: {_why}"))
        for _k,_why in _best_ask_line_holds(p): out.append((p.get('name'),_k,f"{who}: {_why}"))
        if not (isinstance(p.get('units'),str) and p['units'] in _UNIT_LADDER):
            out.append((p.get('name'),'units_ladder',f"{who}: units {p.get('units')!r} not on the ladder (5u, 6u, 7u, 8u, 9u, 10u)"))
        if not _has_kalshi_market(p):
            out.append((p.get('name'),'kalshi_market',f"{who}: no Kalshi market (ticker and side yes|no required)"))
        ba=p.get('best_ask')
        venue=str((ba or {}).get('venue') or p.get('best_book') or '').strip().lower() if isinstance(ba,dict) or ba is None else ''
        compared=ba.get('compared') if isinstance(ba,dict) else None
        if venue in ('poly','polymarket') and not _POLY_US_PRICED:
            if not (isinstance(compared,list) and any(isinstance(q,dict) and str(q.get('venue') or '').strip().lower() in ('poly','polymarket') for q in compared)):
                out.append((p.get('name'),'excluded_venue',f"{who}: excluded POLY card price without an explicit compared quote"))
        # numeric standing bars (read the fair and the card price from this pick's own fields)
        fair,cost=_fair_of(p),_card_cost_of(p)
        if fair is None or cost is None:
            reason='fair unreadable' if fair is None else 'card price unreadable'
            out.append((p.get('name'),'unreadable_price',f"{who}: {reason}"))
            continue
        gross=round(fair-cost,6)
        net=round(gross-(_kfee_c(cost) if _is_kalshi_priced(p) else 0.0),6)
        if cost>=_ASK_CUT_C: out.append((p.get('name'),'ask_cut',f"{who}: card ask {cost:g}c at or above the 85c cut"))
        _band=_band_of(cost)
        if _band is None: out.append((p.get('name'),'ask_band',f"{who}: card ask {cost:g}c below the {_BAND_MIN_C}c band (owner 2026-10-13: under the band nothing is a pick)"))
        _fl=_floor_for(cost)
        if gross<_fl: out.append((p.get('name'),'gross_bar',f"{who}: gross {gross:g}c below the {_fl:g}c floor of the {_band or _BAND_MIN_C}c band"))
        if net<_fl: out.append((p.get('name'),'net_bar',f"{who}: net {net:g}c below the {_fl:g}c floor of the {_band or _BAND_MIN_C}c band"))
        # no edge at all is never a pick, for anyone: this hold is not a numeric bar and no suspension reaches it (H-02)
        if gross<=0 or net<=0: out.append((p.get('name'),'edge_nonpositive',f"{who}: no edge (gross {gross:g}c, net {net:g}c at a {cost:g}c ask) - a pick with no edge is never a pick, and no waiver reaches it"))
        # THE EXACT RUNG (H-12): the ladder rung the numbers clear, after fragility (2 drops one rung to a rung it also
        # clears, 3 holds) and the tennis 5u cap - exactly at the fragility the pick carries, and when it carries none,
        # the rung at fragility 0 or the one rung lower fragility 2 gives (the only two sizes those numbers allow)
        u,base=_RUNG_INT.get(p.get('units')),_ladder_rung(cost,gross,net)
        _fr=p.get('fragility')
        if _fr is not None and (type(_fr) is not int or _fr<0):
            out.append((p.get('name'),'fragility',f"{who}: fragility {_fr!r} is not a whole number from 0 (J-097)")); _fr=None
        _ten=str(p.get('espn_league') or '').strip().lower().split('/')[0]=='tennis'
        _fin={_final_rung(cost,gross,net,f,_ten) for f in ((_fr,) if _fr is not None else (0,2))}
        _hi=max(_fin)
        if u is not None and base and u>_hi:
            out.append((p.get('name'),'units_over_rung',f"{who}: units {p.get('units')!r} over the ladder rung {_hi}u its ask and edge clear (ask {cost:g}c, gross {gross:g}c, net {net:g}c"+(f", fragility {_fr}" if _fr is not None else '')+")"))
        elif u is not None and base:
            # the page prints '<N>u · <band>c band · <floor>c floor' beside the pick, so the pick must have CLEARED that rung's band and floor (owner 2026-10-13)
            _b,_f=_RUNG_BF[u]
            if round(cost,6)<_b or round(gross,6)<_f or round(net,6)<_f:
                out.append((p.get('name'),'units_rung_not_cleared',f"{who}: units {p.get('units')!r} name the {_b}c band and {_f}c floor, which this pick did not clear (ask {cost:g}c, gross {gross:g}c, net {net:g}c)"))
            elif u not in _fin:
                out.append((p.get('name'),'units_under_rung',f"{who}: units {p.get('units')!r} under the ladder rung {_hi}u its ask and edge clear (ask {cost:g}c, gross {gross:g}c, net {net:g}c"+(f", fragility {_fr}" if _fr is not None else '')+") - a pick is sized at its rung, not below it"))
        ba=p.get('best_ask')  # card_american must equal the best ask of its recorded venues
        if isinstance(ba,dict) and isinstance(ba.get('compared'),list) and ba['compared']:
            costs=[c for c in (_venue_cost(q.get('venue'),q.get('price')) for q in ba['compared'] if isinstance(q,dict)) if c is not None]
            kb=p.get('kalshi')
            if isinstance(kb,dict) and _rnum(kb.get('cents')) is not None: costs.append(float(kb['cents']))
            cardc=_cost_from_american(_as_american(p))
            if costs and cardc is not None and abs(cardc-min(costs))>1.0:
                out.append((p.get('name'),'best_ask',f"{who}: card price {cardc:g}c is not the best recorded ask {min(costs):g}c"))
    # parlay: 2-4 legs (J-098), each a pick on the card, clearing 2c gross and 2c net (ruling (2))
    par=m.get('parlay')
    legs=par.get('legs') if isinstance(par,dict) else None
    if isinstance(legs,list) and len(legs)>=2 and all(isinstance(x,str) and x for x in legs):
        if len(legs)>4:
            out.append((None,'parlay_length',f"parlay: {len(legs)} legs - J-098 allows 2-4"))
        by={}
        for p in picks: by.setdefault(p.get('name'),[]).append(p)
        lp=[by[l][0] for l in legs if len(by.get(l,[]))==1]
        if len(lp)==len(legs):
            dec=all_in=fp=1.0; ok=True
            for p in lp:
                am,f,cost=_as_american(p),_fair_of(p),_card_cost_of(p)
                if am is None or f is None or cost is None: ok=False; break
                d=(1+100/abs(am)) if am<0 else (1+am/100)
                dec*=d; all_in*=(cost+(_kfee_c(cost) if _is_kalshi_priced(p) else 0.0))/100; fp*=f/100
            if ok:
                pcost,pfee=100/dec,None; pfee=100*all_in-pcost
                q=par.get('best_ask')
                if isinstance(q,dict):
                    qc=_venue_cost(q.get('venue'),q.get('price'))
                    if qc is not None:
                        qfee=_kfee_c(qc) if str(q.get('venue') or '').strip().lower()=='kalshi' else 0.0
                        if (qc,qfee)<(pcost,pfee): pcost,pfee=qc,qfee
                pg,pn=round(100*fp-pcost,6),round(100*fp-pcost-pfee,6)
                if pg<2: out.append((None,'parlay_gross',f"parlay: gross {pg:g}c below the 2c parlay bar"))
                if pn<2: out.append((None,'parlay_net',f"parlay: net {pn:g}c below the 2c parlay bar"))
    return out
# --- owner suspension of ruling 2026-10-02 (4), numeric bars only (owner, typed in the operator chat 2026-10-03
# about 7:20 AM PT, option B: suspend rule (4) for that day so the named owner-directed picks with a sub-bar
# disclosure can post; card corrected by the owner to six picks about 7:44 AM PT). The hold above stays a hard
# gate: this is a narrow, logged waiver, never a removal.
# slates/owner_rule_suspensions.jsonl is append-only, one JSON object per line: {date, rule, scope, picks,
# approved, logged_at}, every pick an object {name, eid, units} (non-empty strings). A held item is waived ONLY
# when a line has date == this manifest's date (exact string), rule == "2026-10-02 (4)" and scope == "numeric",
# the item is a numeric bar (gross or net below the floor of its band, units over
# the ladder rung its ask and edge clear) and its pick name is exactly a logged name - and the whole waiver is refused (nothing
# waived) unless ALL of these hold: the card_note, the note the page actually renders, carries the disclosure
# stated positively ("owner-directed" or "owner directive", and "sub-bar", any case, as whole words, and none of
# them negated: a no/not/non-/never/without/neither/nor/none/n't word earlier in its clause, or a bare "no" right
# after it, refuses the waiver - "not owner-directed" and "no owner directive" disclose nothing); no logged name is
# on more than one card pick and no name is logged twice with different entries; and every waived pick plays on
# the logged date (its game.commence, which must carry an explicit UTC offset, read in America/Los_Angeles by _pt_day
# - stricter than _pt_date, which reads a zoneless commence as UTC: here it binds to no date) and carries exactly its
# logged eid (game.eid) and units. Never suspendable: a Las Vegas team, a bout at a Las Vegas venue or at no venue given,
# a pick with no edge at all (gross or net at or under 0), units under the rung its numbers clear, a fragility that is not
# a whole number, units off the ladder, a card ask at or above
# the 85c cut or under the 60c band, a card price that is not the best recorded ask, a spread name or pick_line that disagrees with its
# line, a best-ask quote at another line, every parlay item. The card builds only when EVERY held item is waived; one unwaived item holds it exactly as
# before (exit 3, nothing written). An unreadable or malformed log (any line not a well-formed record: a date that
# is not a YYYY-MM-DD calendar date, or a logged_at without an explicit UTC offset, included) waives nothing. The
# log is read only for a held card, so a card with no holds builds identically.
_SUSPEND_RULE='2026-10-02 (4)'
_SUSPEND_KINDS=frozenset(('gross_bar','net_bar','units_over_rung','units_rung_not_cleared'))
_SUSPEND_LOG=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','slates','owner_rule_suspensions.jsonl')
def _ymd(v):
    # a strict 'YYYY-MM-DD' calendar date (datetime.date), else None
    if not (isinstance(v,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}',v)): return None
    try:
        import datetime as _dt
        return _dt.date.fromisoformat(v)
    except ValueError: return None
def _aware_ts(v):
    # an ISO timestamp WITH an explicit UTC offset ('Z' or +hh:mm) as an aware datetime, else None
    try:
        import datetime as _dt
        t=_dt.datetime.fromisoformat(v.replace('Z','+00:00'))
    except Exception: return None
    return t if t.tzinfo is not None and t.utcoffset() is not None else None
_DISCLOSE_RX=re.compile(r"(?<![a-z0-9])(owner-directed|owner directives?|sub-bars?)(?![a-z0-9])")
_DISCLOSE_NEG=frozenset(('no','not','non','never','without','neither','nor','none','nothing','nobody','cannot',
                         'lacks','lacking','absent','excluding','except'))
_CLAUSE_CUT=re.compile(r"[.;:!?()\[\]{},\n]|\s[-\u2013\u2014]+\s|[\u2013\u2014]")
def _disclosure_problem(note):
    # -> None when the card_note discloses positively ("owner-directed" or "owner directive", and "sub-bar"), else why
    cn=note.lower().replace('\u2019',"'") if isinstance(note,str) else ''
    seen=set()
    for mo in _DISCLOSE_RX.finditer(cn):
        clause=_CLAUSE_CUT.split(cn[:mo.start()])[-1]
        neg=any(w in _DISCLOSE_NEG or w.endswith("n't") for w in re.findall(r"[a-z]+(?:'[a-z]+)?",clause))
        tail=re.match(r"\s*[:?=\-\u2013\u2014]\s*(?:no|not|none|false|n/a)\s*(?:[.;,!?)\n]|$)",cn[mo.end():])
        if neg or tail:
            return f'"{mo.group(1)}" is negated ("{(clause.strip()+" "+mo.group(1)).strip()}{tail.group(0).rstrip() if tail else ""}")'
        seen.add('sub-bar' if mo.group(1).startswith('sub-bar') else 'owner')
    if seen!={'owner','sub-bar'}: return 'it is missing'
    return None
def _suspension_records(path):
    # -> (records, None), or (None, why) when the log cannot be trusted as a whole (fail closed)
    try: raw=open(path,encoding='utf-8').read()
    except FileNotFoundError: return [],None
    except Exception as e: return None,f'unreadable ({type(e).__name__})'
    _s=lambda v: isinstance(v,str) and bool(v.strip())
    recs=[]
    for n,ln in enumerate(raw.splitlines(),1):
        try: r=json.loads(ln)
        except Exception: return None,f'line {n} is not JSON'
        if not (isinstance(r,dict) and all(_s(r.get(k)) for k in ('date','rule','scope','approved','logged_at'))
                and isinstance(r.get('picks'),list) and r['picks']
                and all(isinstance(x,dict) and all(_s(x.get(k)) for k in ('name','eid','units')) for x in r['picks'])):
            return None,f'line {n} is not a well-formed suspension record'
        if r.get('kind')=='fair_band' or 'fair_band' in (r.get('kinds') or []) or r.get('scope')=='fair_band':
            return None,f'line {n} names retired fair_band - nothing waived'
        if _ymd(r['date']) is None: return None,f"line {n} date {r['date']!r} is not a YYYY-MM-DD calendar date"
        if _aware_ts(r['logged_at']) is None: return None,f"line {n} logged_at {r['logged_at']!r} has no explicit UTC offset"
        recs.append(r)
    return recs,None
def _owner_waivers(m,holds):
    # -> ([(held item, approved)], note when a suspension for this date exists but waives nothing, or None)
    recs,bad=_suspension_records(_SUSPEND_LOG)
    if recs is None: return [],f'slates/owner_rule_suspensions.jsonl {bad} - nothing waived'
    d=m.get('date'); dday=_ymd(d)  # every date compared below is a calendar date in America/Los_Angeles
    lines=[r for r in recs if dday is not None and _ymd(r['date'])==dday and r['rule']==_SUSPEND_RULE and r['scope']=='numeric']
    if not lines: return [],None
    _dp=_disclosure_problem(m.get('card_note'))
    if _dp:
        return [],(f'the {d} suspension needs the card_note disclosure stated positively ("owner-directed" or "owner directive", '
                   f'and "sub-bar"); {_dp} - nothing waived')
    logged={}
    for r in lines:
        for e in r['picks']:
            k=(e['eid'],e['units'])
            if logged.setdefault(e['name'],(k,r['approved']))[0]!=k:
                return [],f"pick {e['name']!r} is logged twice with different entries - nothing waived"
    cards=[p for p in (m.get('picks') or []) if isinstance(p,dict)]
    dup=sorted(n for n in logged if sum(1 for p in cards if p.get('name')==n)>1)
    if dup: return [],f"logged pick name(s) on more than one card pick: {', '.join(repr(n) for n in dup)} - nothing waived"
    out=[]
    for it in holds:
        name,kind,_msg=it
        if kind not in _SUSPEND_KINDS or not isinstance(name,str) or name not in logged: continue
        (eid,units),appr=logged[name]
        p=next((p for p in cards if p.get('name')==name),{})
        g=p.get('game') if isinstance(p.get('game'),dict) else {}
        c=g.get('commence')
        pday=_pt_day(c) if isinstance(c,str) else None
        if pday!=dday:
            why=f": game.commence {c!r} is not an ISO timestamp with an explicit UTC offset" if (pday is None and c) else ''
            return [],f"pick {name!r} plays on {pday.isoformat() if pday else 'no date'} (Pacific{why}), not the logged {d} - nothing waived"
        if g.get('eid')!=eid or p.get('units')!=units:
            return [],(f"pick {name!r} (eid {g.get('eid')!r}, units {p.get('units')!r}) does not match its logged entry "
                       f"(eid {eid!r}, units {units!r}) - nothing waived")
        out.append((it,appr))
    return out,None
_RULE_HOLDS=_standing_rule_holds(man)
if _RULE_HOLDS:
    _WAIVED,_WAIVE_NOTE=_owner_waivers(man,_RULE_HOLDS)
    if _WAIVED and len(_WAIVED)==len(_RULE_HOLDS):
        print(f"OWNER SUSPENSION: rule {_SUSPEND_RULE} suspended for {man.get('date')} (approved: "
              +' ; '.join(dict.fromkeys(a for _,a in _WAIVED))+') - waived: '+' | '.join(it[2] for it,_ in _WAIVED), file=sys.stderr)
        _urf("EXECUTE","C=3 F=2 R=2 U=1 V=3 CE=0 T=high","owner suspension of standing rule 2026-10-02 (4)",
             f"{len(_WAIVED)} numeric hold(s) waived for {man.get('date')} by the logged owner approval in slates/owner_rule_suspensions.jsonl "
             "(logged picks only, each unique on the card, played that day, bound to its logged eid and units; owner-directed sub-bar "
             "disclosure in the rendered card_note); the Vegas, ladder, 85c-cut, best-ask and parlay rules stay hard")
    else:
        if _WAIVED: _WAIVE_NOTE=f"the {man.get('date')} suspension covers {len(_WAIVED)} of {len(_RULE_HOLDS)} held item(s); the rest hold the card - nothing waived"
        if _WAIVE_NOTE: print(f'owner suspension not applied: {_WAIVE_NOTE}', file=sys.stderr)
        print('BUILD FAILED: card hold - standing rules are hard gates with no override (owner ruling 2026-10-02 (4)): '
              +' | '.join(it[2] for it in _RULE_HOLDS)+' - rebuild the card with build_manifest.py', file=sys.stderr)
        _urf("ABORT","C=3 F=0 R=3 U=1 V=3 CE=0 T=high","standing-rules card hold",f"{len(_RULE_HOLDS)} violation(s) on the landed card; nothing written")
        sys.exit(3)
out=sys.argv[2] if len(sys.argv)>2 else '/home/sandbox/gh_page/index.html'
BOOKS=[('BetRivers','BR'),('DraftKings','DK'),('Hard Rock','HR'),('Kalshi','KAL'),('BetMGM','MGM'),('Polymarket','POLY'),('theScore','TSB')]  # FD sportsbook removed site-wide (his standing 'FD removed' spec, scope settled 8:37 PM via main: no FD sportsbook chips anywhere; FD Predicts arm is a separate prediction-market row and stays)  # alphabetical by displayed chip label (his Sep 25 9:19 AM spec: alphabetical chips; audit Sep 26 caught combo order regressed - root fix is the shared order, solo+combo read the same sequence)  # U-GEO-003: ESPN BET is DEAD - dropped at ingestion, never mapped (tester gate). theScore Bet is the single canonical arm (one chip per arm).
BKDOM={'DK':'draftkings.com','FD':'fanduel.com','TSB':'thescore.bet','HR':'hardrock.bet','MGM':'betmgm.com','BR':'betrivers.com','KAL':'kalshi.com','POLY':'polymarket.com','B365':'bet365.com','FAN':'fanatics.com','DKP':'predictions.draftkings.com','FDP':'fanduel.com'}
_POLY_US_ABBR={'nyl':'ny'}
def _poly_us_url(slug):
    # polymarket.us serves events under /sports/<sport>/<slug>, NOT /event/<slug> (soft-404 shell).
    # .us team abbrs diverge from .com slugs for shared-city teams (verified 9/27: wnba-nyl-min -> wnba-ny-min).
    parts=slug.split('-'); sport=parts[0]
    parts=[parts[0]]+[_POLY_US_ABBR.get(x,x) for x in parts[1:]]
    return 'https://polymarket.us/sports/'+sport+'/'+'-'.join(parts)

# Brand fills (user 9/24 10:48 PM): every chip filled with the platform's own brand colors. (bg, fg)
BKFILL={'DK':('#0b0e11','#53d337'),'FD':('#e7f3ff','#0e6fd0'),'TSB':('#0d1b2e','#4d94ff'),'HR':('#faf3dd','#8a6d1a'),'MGM':('#f5f0e4','#7a6226'),'BR':('#e3f5fc','#0278a6'),'KAL':('#e6f9f3','#0a7c5c'),'POLY':('#e8f3fc','#1a6db0'),'B365':('#fff9db','#6b5900'),'FAN':('#f0f0f2','#1a1a1a'),'DKP':('#0b1a0e','#9be25f'),'FDP':('#e7f3ff','#4d9de0')}
def bkimg(short):
    d=BKDOM.get(short)
    return f'<img class="bklogo" src="https://www.google.com/s2/favicons?domain={d}&sz=128" alt="" onerror="this.remove()">' if d else ''
def bkstyle(short):
    bf=BKFILL.get(short)
    return f' data-bk="{short}" style="background:{bf[0]};border-color:{bf[0]};color:{bf[1]}"' if bf else ''
def _rh(x):
    # half-up rounding, identical to JS Math.round - Python round() is banker's and drifted card vs game-page ML display (sentinel 9/26: POLY 68c showed -212 card / -213 game header)
    import math
    return int(math.floor(float(x)+0.5))
def _clbl(c):
    # U-DISP-001: PM-arm chips display cents (57c, 38.2c); comparison math stays American via c2ml_int
    return ('%g'%round(c,1))+'c'
def c2ml_int(c):
    # raw American int for star/range math even when the display goes cents notation (main 11:11)
    c=_rh(c)
    if c<=0 or c>=100: return None
    return -(_rh(c/(100-c)*100)) if c>=50 else _rh((100-c)/c*100)
def c2ml(c):
    c=_rh(c)
    if c<=0: return str(c)
    if c>=100: return f"{c}c"  # 100c ask: American odds can't express it - exchange-native cents (main 11:11)
    ml=_rh(c/(100-c)*100) if c>=50 else _rh((100-c)/c*100)
    return ('-' if c>=50 else '+')+str(ml)
def _pt_time(iso):
    try:
        import datetime as _dt
        from zoneinfo import ZoneInfo
        t=_dt.datetime.fromisoformat((iso or '').replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles'))
        return t.strftime('%I:%M %p').lstrip('0')+' PT'
    except Exception: return ''
def _is_underway(g):
    try:
        import datetime as _dt
        c=(g or {}).get('commence')
        if not c: return False
        return _dt.datetime.now(_dt.timezone.utc)>=_dt.datetime.fromisoformat(c.replace('Z','+00:00'))
    except Exception: return False
def _pct_half_up(w,l,dp):
    # W/L percent rounded half-up in exact integer arithmetic - the page's JS toFixed rule. Python's
    # %-format rounds an exact tie to even: 21-11 baked 65.62% and the client then showed 65.63%.
    n=w+l
    if n<=0: return ''
    sc=10**dp
    q=(200*sc*w+n)//(2*n)
    return str(q//sc)+(('.'+str(q%sc).zfill(dp)) if dp else '')
def wl_pct_line(rec):
    try:
        w,l=[int(x) for x in str(rec).split('-')]
        if w+l<=0: return ''
        return f'<div class="yesrec" id="rpWlPct">W/L: {_pct_half_up(w,l,1)}%</div>'
    except Exception:
        return ''
LG_LABEL={'baseball/mlb':'MLB','football/nfl':'NFL','basketball/nba':'NBA','hockey/nhl':'NHL','basketball/wnba':'WNBA','football/college-football':'CFB','basketball/college-basketball':'CBB','tennis':'Tennis','tennis/atp':'ATP','tennis/wta':'WTA','soccer/usa.1':'MLS','soccer/usa.nwsl':'NWSL','golf/pga':'PGA','racing/nascar':'NASCAR','mma/ufc':'UFC','boxing':'Boxing'}
def poly_event_slug(url):
    try: return url.split('/event/')[1].split('/')[0]
    except Exception: return None
def poly_sub(url):
    try:
        parts=url.split('/event/')[1].split('/')
        return parts[1] if len(parts)>1 and parts[1] else None
    except Exception: return None
def poly_price(url,kw,won_ok=False):
    slug=poly_event_slug(url)
    if not slug: return None
    try:
        # Authenticated POLY transport (owner directive Sep 27): gateway.polymarket.us signed reads
        # are primary whenever POLYMARKET_API_KEY_ID/SECRET are present (CI). Secrets present but the
        # read failing -> fail closed (None), NEVER a silent public fallback on authed runners.
        # No secrets (local verification builds) -> legacy public gamma, so chip presence stays true.
        import os as _pos, sys as _psys
        _psys.path.insert(0, _pos.path.dirname(_pos.path.abspath(__file__)))
        import poly_us as _pus
        if _pos.environ.get('POLYMARKET_API_KEY_ID') and _pos.environ.get('POLYMARKET_API_SECRET'):
            ev=_pus.gamma_shaped(slug)
            if not ev: return None
        else:
            import urllib.request
            req=urllib.request.Request(f'https://gamma-api.polymarket.com/events?slug={slug}',headers={'User-Agent':'Mozilla/5.0'})
            with urllib.request.urlopen(req,timeout=10) as r:
                ev=json.load(r)
        if not ev: return None
        kwl=kw.lower(); sub=poly_sub(url); mkts=ev[0].get('markets') or []
        target=None
        if sub:
            for m in mkts:
                if m.get('slug')==sub: target=m; break
        if target is None:
            for m in mkts:
                q=str(m.get('question') or '')
                if ':' in q: continue
                try: outs=json.loads(m.get('outcomes') or '[]')
                except Exception: continue
                if any(kwl in str(o).lower() for o in outs): target=m; break
        yn=False
        if target is None:
            for m in mkts:  # soccer-style 'Will <team> win ...' Yes/No markets: match by question, price = Yes
                q=str(m.get('question') or '').lower()
                if q.startswith('will ') and ' win' in q and kwl in q:
                    target=m; yn=True; break
        if target is None: return None
        outs=json.loads(target.get('outcomes') or '[]'); prs=json.loads(target.get('outcomePrices') or '[]')
        if yn and outs==['Yes','No'] and prs:
            c=round(float(prs[0])*100)
            if 0<c<100: return c
            return None
        for i,o in enumerate(outs):
            if kwl in str(o).lower() and i<len(prs):
                c=round(float(prs[i])*100)
                if 0<c<100: return c
                if won_ok and target.get('closed'):
                    if c==100: return 100  # resolved win - leg is home, factor 1
                    if c==0: return 0      # resolved loss - leg is dead; combo marks dead, chip is NEVER dropped (class fix 9/25: leg close = status update only)
    except Exception: return None
    return None
def _load_prefill(path, wrap=False, demote=False):
    out={}
    def _deesc(x):
        if isinstance(x,str): return _rawurl(x)
        if isinstance(x,dict): return {k:_deesc(v) for k,v in x.items()}
        if isinstance(x,list): return [_deesc(v) for v in x]
        return x
    try:
        for g in json.load(open(path)):
            books=_deesc(g.get('books',{}))
            out.setdefault((g['away'],g['home']),[]).append((g.get('commence'), {'books':books} if wrap else books))
    except Exception as e:
        # Sep 26 chaos-drill fix: a missing/unreadable prefill must NEVER be silent (empty odds column class) -
        # chips degrade to manifest-only books and the build log says so loudly.
        # Sep 30 (parent 10:00 AM): when the caller proves the manifest's books_sp seam covers
        # every non-prop pick, an ABSENT file is the steady state (no producer exists) - demote
        # to info. Corrupt/unreadable files and partial coverage stay loud.
        if demote:
            print(f'prefill info: {path} absent - manifest books_sp covers all non-prop picks (Sep 29 seam), chips render from the card', file=sys.stderr)
        else:
            print(f'PREFILL WARNING: {path} unavailable ({type(e).__name__}) - sportsbook chips degrade to manifest-only books', file=sys.stderr)
        return out
    print(f'prefill: {sum(len(v) for v in out.values())} slates from {path}', file=sys.stderr)
    return out
HIST={}
def _prefill_path(name):
    # Sep 26: repo-local prefill (next to the manifest or cwd) beats the pipeline's /tmp scratch path -
    # a hardcoded /tmp path silently zeroed sportsbook chips for any build outside the pipeline container.
    # slates/<name> comes first: refresh.sh copies each run's fresh Odds API pull there and commits it,
    # so the refresh build and the record-final rebuild both read the latest pull. A repo-root copy is
    # never refreshed by any job and must not shadow it (it froze every refresh on a Sep 26 pull).
    _md=os.path.dirname(os.path.abspath(sys.argv[1]))
    for c in (os.path.join(_md,'slates',name), os.path.join(_md,name), name, '/tmp/'+name):
        if os.path.exists(c): return c
    return '/tmp/'+name
pre=_load_prefill(_prefill_path('odds_prefill.json'))

def _espn_get(url):
    import urllib.request
    # ESPN 403s a bare 'Mozilla/5.0' UA (verified Sep 25); urllib default UA passes.
    with urllib.request.urlopen(url,timeout=12) as r: return json.load(r)

# MLB form fallback (Sep 29): ESPN's team schedule endpoint stopped returning completed MLB
# events (Yankees observed; all 30 MLB teams affected) - Form/Last 10, streak, upcoming and
# the next-event line all rendered empty. MLB Stats API is free and keyless; use it as
# fallback whenever ESPN yields no completed MLB games. ESPN id -> MLBAM id map verified live
# against both endpoints Sep 29 (30/30 exact-name match).
_MLBAM={'1':'110','2':'111','3':'108','4':'145','5':'114','6':'116','7':'118','8':'158','9':'142','10':'147','11':'133','12':'136','13':'140','14':'141','15':'144','16':'112','17':'113','18':'117','19':'119','20':'120','21':'121','22':'143','23':'134','24':'138','25':'135','26':'137','27':'115','28':'146','29':'109','30':'139'}
def mlb_form_fallback(tid,_get,today_iso):
    mid=_MLBAM.get(str(tid))
    if not mid: return None
    import datetime as _dm
    start=(_dm.date.fromisoformat(today_iso)-_dm.timedelta(days=21)).isoformat()
    sj=_get('https://statsapi.mlb.com/api/v1/schedule?sportId=1&teamId=%s&startDate=%s&endDate=%s&hydrate=linescore'%(mid,start,today_iso))
    last5=[]; scored=[]; upcoming=[]; nxt=None
    for d in sj.get('dates',[]):
        for g in d.get('games',[]):
            st=((g.get('status') or {}).get('abstractGameState')) or ''
            teams=g.get('teams') or {}
            home=teams.get('home') or {}; away=teams.get('away') or {}
            mine=home if str((home.get('team') or {}).get('id'))==str(mid) else away
            opp=away if mine is home else home
            opp_abbr=((opp.get('team') or {}).get('abbreviation')) or ((opp.get('team') or {}).get('name',''))
            loc='vs' if mine is home else '@'
            dtg=str(d.get('date',''))
            if st=='Final':
                ms=mine.get('score'); os_=opp.get('score')
                if ms is None or os_ is None: continue
                wl='W' if ms>os_ else ('L' if ms<os_ else 'T')
                last5.append('%s %d-%d %s %s \u00b7 %s'%(wl,ms,os_,loc,opp_abbr,dtg[5:]))
                scored.append((ms,os_))
            elif dtg>=today_iso:
                if len(upcoming)<3: upcoming.append('%s %s \u00b7 %s'%(loc,opp_abbr,dtg[5:]))
                cm=g.get('gameDate','')
                if cm and (nxt is None or cm<nxt['commence']):
                    nxt={'commence':cm,'eid':'','away':(away.get('team') or {}).get('name',''),'home':(home.get('team') or {}).get('name','')}
    return {'last5':last5,'scored':scored,'upcoming':upcoming,'next':nxt}
# end mlb_form_fallback

def team_meta(man):
    meta={}
    lgs={p.get('espn_league','') for p in man.get('picks',[]) if p.get('espn_league')}
    # logos bind to the CARD's own dates - a preview card's teams are not on today's board
    dates=set()
    for p in man.get('picks',[]):
        c=(((p.get('game') or {}).get('commence','') or '')[:10]).replace('-','')
        if c: dates.add(c)
    dates.add('')  # today as fallback (live rows)
    for lg in lgs:
        for d in dates:
            try:
                qs=('dates='+d if d else '')
                if lg=='football/college-football': qs+=(('&' if qs else '')+'groups=80&limit=400')
                sb=_espn_get('https://site.api.espn.com/apis/site/v2/sports/%s/scoreboard'%lg+('?'+qs if qs else ''))
                for ev in sb.get('events',[]):
                    # every competition, not just [0]: combat-sport cards carry each fight as its
                    # own competition under one event - first-fight-only meta blanked the rest
                    for comp in (ev.get('competitions') or []):
                        for c in comp.get('competitors',[]):
                            t=c.get('team') or {}
                            a=c.get('athlete') or {}
                            # individual sports (MMA/boxing/tennis): no team object - the athlete is the
                            # entity; header imagery falls back logo -> headshot -> country flag
                            # (broadcast-style, feed-honest; blank beats wrong when the feed has nothing)
                            nm=t.get('displayName','') or a.get('displayName','')
                            if not nm: continue
                            _hs=a.get('headshot') or {}
                            _fl=a.get('flag') or {}
                            meta[(lg,nm)]={'id':t.get('id') or a.get('id'),'abbr':t.get('abbreviation',''),
                                'logo':t.get('logo','') or (_hs.get('href','') if isinstance(_hs,dict) else _hs or '') or (_fl.get('href','') if isinstance(_fl,dict) else _fl or ''),
                                'record':(c.get('records') or [{}])[0].get('summary','')}
            except Exception: pass
    return meta

TEAM_META={}


# Sep 30 (parent 10:00 AM): no refresh-chain producer has ever written odds_prefill_sp.json, so
# the warning above fired every run as noise. The Sep 29 standing-order seam carries books_sp in
# the manifest and _merge_manifest_books folds it under live prefill - a missing file only costs
# live-price freshness, never chips. Demote iff the manifest covers books_sp for all non-prop picks.
def _sp_covered(man_):
    for _p in man_.get('picks',[]):
        if _p.get('market_class')=='prop' or not _p.get('game'): continue
        if not (isinstance(_p.get('books_sp'),dict) and _p.get('books_sp')): return False
    return True
_sp_path=_prefill_path('odds_prefill_sp.json')
pre_sp=_load_prefill(_sp_path, wrap=True, demote=(_sp_covered(man) and not os.path.exists(_sp_path)))

# Sep 29 standing order (phonemsg-01M3PXTWRCN8EE6YQ8WS2H6Z66): all-books pricing rides IN the manifest
# (analysis books_prefill_pull.py seam, exact prefill shapes) - a missing/stale prefill file can never
# strip sportsbook chips off the card again. Manifest books merge UNDER live prefill (live wins per-book);
# FD sportsbook never renders (standing spec); state gating stays client-side (rpBookLive/RP_LEGAL_STATE).
# Prop picks are skipped: game-market books on a prop card would be wrong-market chips.
def _merge_manifest_books(man_, pre_, pre_sp_):
    n=0
    for _p in man_.get('picks',[]):
        if _p.get('market_class')=='prop': continue
        _g=_p.get('game') or {}
        _key=(_g.get('away'),_g.get('home'))
        if not all(_key): continue
        _cm=_g.get('commence')
        for _slot,_dst,_wrap in ((_p.get('books'),pre_,False),(_p.get('books_sp'),pre_sp_,True)):
            if not (isinstance(_slot,dict) and _slot): continue
            _c=_dst.setdefault(_key,[])
            _hit=None
            for _cm0,_bd in _c:
                if _cm0==_cm and isinstance(_bd,dict): _hit=_bd; break
            if _hit is None:
                _c.append((_cm,{'books':dict(_slot)} if _wrap else dict(_slot)))
            else:
                _bb=_hit.setdefault('books',{}) if _wrap else _hit
                for _bk,_bv in _slot.items():
                    if _bk=='state_templates' and isinstance(_bv,dict):
                        _st=_bb.setdefault('state_templates',{})
                        for _k2,_v2 in _bv.items(): _st.setdefault(_k2,_v2)
                    else: _bb.setdefault(_bk,_bv)
            n+=1
    if n: print(f'manifest books: merged all-books pricing for {n} pick-markets (standing Sep 29 seam)', file=sys.stderr)
_merge_manifest_books(man, pre, pre_sp)
# J-106 (Sep 26): shipped book links freeze with the card. Prefill only knows live/upcoming
# games - a refresh rebuild for a settled game used to find nothing and DROP the chips
# (the Orioles-row regression he caught). shipped_books.json is committed with the site:
# fresh resolutions record into it every build; settled/missing games fall back to it.
SHIPPED={}
try:
    SHIPPED=json.load(open('shipped_books.json'))
    for _sk,_bm in SHIPPED.items():
        for _bn,_be in list(_bm.items()):
            if isinstance(_be,dict) and _be.get('link'): _be['link']=_rawurl(_be['link'])
except Exception: SHIPPED={}
NEWSHIPPED={}
# J-099+ (swamp+tester Sep 26): entry price AND entry timestamp are ONE immutable provenance pair,
# sourced from the original card record and carried in the shipped ledger keyed by card date.
# No publish path can re-stamp an entry: a rewritten manifest.updated only feeds the FIRST seed of a new card day.
import datetime as _dtc
def _card_date_of(m):
    # Sep 27 swamp kill (archived game-4..11 wore Saturday's 7:21 AM lock): the card date belongs to
    # the CARD, not the clock - derive from the picks' commence dates (PT), today only as a gameless
    # fallback, and that today is the Pacific date (_pt_today, C-2.2), never the machine's: the machine clock made
    # post-midnight rebuilds pin whatever lock the ledger carried.
    from collections import Counter as _Ct
    _ds=[_pt_date((p.get('game') or {}).get('commence','')) for p in m.get('picks',[]) if isinstance(p,dict)]
    _ds=[d for d in _ds if d]
    return _Ct(_ds).most_common(1)[0][0] if _ds else _pt_today()
_CARD_DATE=_card_date_of(man)
# the date header's ISO date (rpDateRoll compares it with today's PT date, never the label text):
# the manifest date the label names, else the card's own date
_RPDATE_ISO=str(man.get('date') or '') if re.fullmatch(r'\d{4}-\d{2}-\d{2}',str(man.get('date') or '')) else _CARD_DATE
_MAN_SHA=_PC_HASH  # card identity: canonical pick-content hash (tester hold Sep 27) - volatile
# operational fields (num/result/_final/polycents/kalshi.cents/dkp snapshots, updated stamp,
# formatting) never move it, so a same-card rebuild keeps the pin; real pick content moves it.
_cardprev=SHIPPED.get('__card__') or {}
# precedence (tester gate 5): the shipped-ledger pin WINS, but only on PROVEN card identity -
# same card date AND same canonical pick-content identity (teams/side/odds/units/commence;
# updated stamps, graded results, and formatting mutations do NOT move the pin). Sep 27:
# date-only matching let the live card's lock bleed
# into a same-day rebuild of a different card (the archived Friday-night 8-game card).
_pin_ok=_cardprev.get('date')==_CARD_DATE and _cardprev.get('picks_sha')==_MAN_SHA
_cts=[p.get('card_ts') for p in man.get('picks',[]) if p.get('card_ts')]
_ct_lock=None
if _cts:
    _c0=min(_cts)  # canonical provenance (main Sep 27 7:26): lock label carries the original ledger card_ts, never a rebuild restamp
    from zoneinfo import ZoneInfo as _ZI
    _c0d=_dtc.datetime.fromisoformat(_c0.replace('Z','+00:00')).astimezone(_ZI('America/Los_Angeles'))
    _ct_lock=_c0d.strftime('%b %d').replace(' 0',' ')+', '+_pt_time(_c0)
# posted_at (optional manifest field, ISO 8601): the card's real first-publication time. A card landed
# by hand or after its games carries it instead of card_ts; the page shows it as the card's time and
# says "after start" for any game that began before it. manifest.updated is a file-write time: it is
# never shown as a lock (an empty card's updated stamp once read as "8:42 AM - locked" on a later card).
_POSTED_AT=str(man.get('posted_at') or '')
def _iso_lock_label(iso):
    try:
        from zoneinfo import ZoneInfo as _ZIp
        _d=_dtc.datetime.fromisoformat(iso.replace('Z','+00:00'))
        if _d.tzinfo is None: return ''
        return _d.astimezone(_ZIp('America/Los_Angeles')).strftime('%b %d').replace(' 0',' ')+', '+_pt_time(iso)
    except Exception: return ''
_POSTED_LBL=_iso_lock_label(_POSTED_AT) if _POSTED_AT else ''
_LOCK_KNOWN=bool((_cardprev.get('locked') if _pin_ok else None) or man.get('entry_locked') or _POSTED_LBL or _ct_lock)
ENTRY_LOCK=(_cardprev.get('locked') if _pin_ok else None) or man.get('entry_locked') or _POSTED_LBL or _ct_lock or man.get('updated','')
_ODDS_CHECKED=man.get('stamp_label')=='odds_checked'  # reconstructed/archive card: odds-check evidence only, no lock event - render "Odds checked <stamp>", never "locked" (main ruling Sep 27)
def _own_card_ts(p):
    # A pick's own first lock (build_manifest card_ts: ledger -> production manifest -> the build that
    # carded it; never restamped). posted_at is the card's NEWEST card_ts, so a pick added later moves
    # it past the earlier picks' locks (r3 review: Yankees carded 9:00 AM for a 1:05 PM first pitch read
    # 'Posted 4:00 PM - after start' once Dodgers was added at 4:00 PM). '' when absent, unreadable or zoneless.
    _ts=str(p.get('card_ts') or '')
    return _ts if _iso_lock_label(_ts) else ''
def _posted_after_start(p,posted=None):
    # posted: the posted_at of the card this pick belongs to (default: the building card's). A game
    # page rebuilt from an earlier card's snapshot passes that card's own posted_at. A pick with its
    # own card_ts is judged by that alone: after start only when it was carded at or after its start.
    posted=_own_card_ts(p) or (_POSTED_AT if posted is None else posted)
    if not _iso_lock_label(posted): return False
    try:
        _gc=_dtc.datetime.fromisoformat(((p.get('game') or {}).get('commence') or '').replace('Z','+00:00'))
        return _gc.tzinfo is not None and _dtc.datetime.fromisoformat(posted.replace('Z','+00:00'))>=_gc
    except Exception: return False
def _stamp_html(p,posted=None):
    # Each pick is stamped from its OWN card_ts: 'after start' only when card_ts >= its own commence,
    # else locked at card_ts. posted_at (the card's) stamps only a pick with no card_ts. The index row
    # and the pick's game page read this same function (build_game_pages), so they never disagree.
    _own=_own_card_ts(p)
    posted=_own or (_POSTED_AT if posted is None else posted)
    if _posted_after_start(p,posted):
        # published after this game began: never a lock claim. Short, and on phones the separator
        # becomes a line break (CSS .lkbr): the old 'Posted Oct 2, 12:30 PM PT - after start' sat
        # in a nowrap, non-shrinking meta group and pushed a 320px page to 381px (game page 397px)
        _ptime=_iso_lock_label(posted).split(', ')[-1].replace(' PT','')  # '12:30 PM', as the locked stamp shows its time
        return 'Posted '+html.escape(_ptime)+'<span class="lkbr"> &middot; </span>after start'
    if _ODDS_CHECKED:
        return 'Odds checked '+html.escape(ENTRY_LOCK)
    if _own:
        return html.escape(_iso_lock_label(_own).split(', ')[-1].replace(' PT',''))+' &middot; locked'
    if not (p.get('locked') or _LOCK_KNOWN):
        return ''  # no lock provenance (no pin, entry_locked, posted_at or card_ts): no lock time is claimed
    return html.escape((p.get('locked') or ENTRY_LOCK).split(', ')[-1].replace(' PT',''))+' &middot; locked'
_today_iso=_pt_today()  # C-2.1: the Pacific date - a machine date ahead of it read the current card as past and skipped the write
if _LOCK_KNOWN and _CARD_DATE>=_today_iso and (_cardprev.get('date')!=_CARD_DATE or not _cardprev.get('locked') or not _cardprev.get('picks_sha')):
    # the ledger tracks the CURRENT card only: a past-dated build (archive rebuild) never writes;
    # a same-date entry without an identity hash (legacy/corrupt) gets replaced by this card's.
    NEWSHIPPED['__card__']={'date':_CARD_DATE,'locked':ENTRY_LOCK,'picks_sha':_MAN_SHA}
# C-2.1: a publish build of a current (today or later) card whose lock is known must leave the ledger with an entry
# for the card's date - written now or already there. Anything else is a lock write skipped in silence: hold.
if os.environ.get('RP_PUBLISH')=='1' and _LOCK_KNOWN and _CARD_DATE>=_today_iso and \
        ((NEWSHIPPED.get('__card__') or _cardprev).get('date')!=_CARD_DATE):
    print(f"BUILD FAILED: card-lock entry for the {_CARD_DATE} card would not be written (Pacific today {_today_iso}, ledger entry "
          f"{_cardprev.get('date') or 'none'}) - a skipped lock write on a current card holds, nothing written", file=sys.stderr)
    sys.exit(3)

# Canonical market truth record (Matrix-mining design, user 9/26): ONE record per
# (source,event,market,side) - price (cents canonical, ml display cache), phase, timestamp,
# verified link, status - drives every chip/star/range/combo. Never parse rendered text into numbers.
_MARKETS=[]
_COLL=[_MARKETS]  # current record collector: index -> _MARKETS; a game page -> its own _PM (data-mr indexes must match the page's injected RP_MARKETS)
def _mkrec(src,ev='',mkt='',side='',ml=None,cents=None,link='',ph='pre_game',ts='',lv='verified',st='ok'):
    if ml is None and cents is None and st=='ok':
        # swamp Sep 26: a null quote must never wear ok/verified - coerced at the record chokepoint
        # itself, loudly, so no present or future call site can bake a lying record.
        print(f"RECORD COERCED: {src} {mkt} {side} null quote carried st=ok - forced st=unknown (fail-closed)", file=sys.stderr)
        st='unknown'
    _COLL[0].append({'src':src,'ev':ev,'mkt':mkt,'side':side,'ml':ml,'c':cents,'link':link,'ph':ph,'ts':ts,'lv':lv,'st':st})
    return ' data-mr="%d"'%(len(_COLL[0])-1)
TEAM_META.update(team_meta(man))
def _meta_for(lg,name):
    m=TEAM_META.get((lg,name))
    if m: return m
    if not name: return {}
    for (l2,n2),v in TEAM_META.items():
        if l2==lg and n2 and (name in n2 or n2 in name): return v
    return {}

LG_BALL={'baseball/mlb':'\u26be','football/nfl':'\U0001f3c8','football/college-football':'\U0001f3c8','basketball/nba':'\U0001f3c0','basketball/wnba':'\U0001f3c0','basketball/college-basketball':'\U0001f3c0','hockey/nhl':'\U0001f3d2','tennis':'\U0001f3be','tennis/atp':'\U0001f3be','tennis/wta':'\U0001f3be','soccer/usa.1':'\u26bd','soccer/usa.nwsl':'\u26bd','golf/pga':'\u26f3','racing/nascar':'\U0001f3ce\U0000fe0f','mma/ufc':'\U0001f94a','boxing':'\U0001f94a'}

def game_instance(game):
    # J-092 (user, Sep 25 10:05 AM): when a team plays twice in a day, every chip must NAME
    # the game instance at tap time so the destination is never ambiguous.
    # Sep 26 builder fix: fall back to the GPK (schedule feed) candidate set when prefill is
    # thin, and match by NEAREST commence - string-exact matching missed on precision drift.
    if not game: return ''
    import datetime as _dt3
    cands=pre.get((game.get('away'),game.get('home')))
    comms=[c for c,_ in cands if c] if cands else []
    if len(comms)<2:
        comms=[c[3] for c in (GPK.get((game.get('away'),game.get('home'))) or []) if len(c)>3 and c[3]]
    if len(comms)<2: return ''
    ordered=sorted(comms)
    com=game.get('commence')
    if com and com in ordered: return f"G{ordered.index(com)+1}"
    try:
        _ct=_dt3.datetime.fromisoformat((com or '').replace('Z','+00:00'))
        def _dd(c):
            try: return abs((_dt3.datetime.fromisoformat(c.replace('Z','+00:00'))-_ct).total_seconds())
            except Exception: return 9e18
        return f"G{ordered.index(min(ordered,key=_dd))+1}"
    except Exception: return ''

def _canon_book(n):
    return {'draftkings':'draftkings','fanduel':'fanduel','espnbet':'espn bet','thescore':'espn bet','hardrockbet':'hard rock','betmgm':'betmgm','betrivers':'betrivers'}.get((n or '').lower(),(n or '').lower())
def _link_ids(u):
    # (event_scoped, selection_scoped) ids inside a book link. Sep 26 chaos drill: selectionIds
    # live in small recycled namespaces (a seat, not the game) - only event-scoped ids (or 2+
    # shared ids) prove a different event.
    ev=set(); sel=set()
    for pat in (r'outcomes=([0-9A-Za-z_]+)', r'marketId=([0-9.]+)', r'#event/(\d+)',
                r'/events?/(\d+)', r'-(\d{8,})(?:\?|$)', r'/event/[a-z0-9%40-]+/(\d{7,})',
                r'betslip/(\d+)'):
        for m in re.finditer(pat,u or ''): ev.add(m.group(1))
    # Sep 26 hotfix: betmgm template options=6:<event>-<market>-<selection> - the old [0-9-]+ pattern
    # captured only the leading '6' as an event id, so EVERY betmgm link shared it and any second
    # slate game >3h away false-rejected every betmgm carryover (live MGM chip drop, build 1790443075).
    # Colon-form carries the real event scope; the plain form keeps legacy behavior, colon excluded.
    for m in re.finditer(r'options=([0-9-]+)(?!:)',u or ''): ev.add(m.group(1).split('-')[0])
    for m in re.finditer(r'options=[0-9]+:([0-9]+)',u or ''): ev.add(m.group(1))
    for m in re.finditer(r'selectionId=(\d+)',u or ''): sel.add(m.group(1))
    # chaos Sep 26: market_selection_id is a UUID - event-unique, one shared UUID is sufficient reject evidence
    for m in re.finditer(r'market_selection_id(?:%5B0%5D|\[0\])=([0-9a-f-]+)',u or ''): ev.add(m.group(1))
    return ev,sel
def _stale_carryover(book_name, link, game):
    # Sep 26 chaos-hardened J-101 defense: reject when an event-scoped id (or 2+ ids) already
    # shipped for a DIFFERENT event (commence delta > 3h; legacy date-prefix entries fall back
    # to date compare). Missing game commence on a screened link = suppress loudly, never bypass.
    if not link or not game: return False
    gc=(game.get('commence','') or '')
    if not gc:
        print(f"STALE SCREEN SUPPRESS: {game.get('away')} @ {game.get('home')} {book_name} - no commence to verify against: {link[:90]}", file=sys.stderr)
        return True
    ev,sel=_link_ids(link)
    if not ev and not sel: return False
    import datetime as _dtc
    try: gct=_dtc.datetime.fromisoformat(gc.replace('Z','+00:00'))
    except Exception: gct=None
    bn=_canon_book(book_name)
    for k,bm in SHIPPED.items():
        parts=k.split('|')
        if len(parts)<3:
            print(f"LEDGER WARNING: malformed shipped_books key {k!r}", file=sys.stderr)
            continue
        kd=parts[2]
        for bn2,be in (bm or {}).items():
            if _canon_book(bn2)!=bn: continue
            ev2,sel2=_link_ids((be or {}).get('link',''))
            shared_ev=ev & ev2
            shared_n=len(shared_ev)+len(sel & sel2)
            if not shared_ev and shared_n<2: continue
            lc=(be or {}).get('commence','')
            same=True
            if lc and gct:
                try:
                    _lt=_dtc.datetime.fromisoformat(lc.replace('Z','+00:00'))
                    if _lt.tzinfo is None: _lt=_lt.replace(tzinfo=_dtc.timezone.utc)  # N1: naive ledger commence = UTC, never degrade to date equality
                    same=abs((_lt-gct).total_seconds())<=3*3600
                except Exception: same=(kd==gc[:10])
            else:
                same=(kd==gc[:10])
            if not same:
                print(f"STALE CARRYOVER REJECTED: {game.get('away')} @ {game.get('home')} {book_name} link reuses a {kd} event id: {link[:90]}", file=sys.stderr)
                return True
    return False
def sel_books(cands, game):
    # J-090 doubleheader fix (user, Sep 25 9:50 AM): match book data to the exact game
    # instance (commence), never the matchup alone. Same-team doubleheader with a
    # missing/unmatched commence -> suppress book links and warn loudly; never link
    # the wrong game.
    if not cands: return {}
    if len(cands)==1:
        _b=cands[0][1]
        # Sep 26: single-candidate slates get the carryover screen too (commence match alone
        # proved insufficient - a fresh-commence slate carried Friday's selection IDs).
        if isinstance(_b,dict):
            for _bn,_bd in list(_b.items()):
                if not isinstance(_bd,dict): continue
                if _bn=='state_templates':
                    for _sb,_srec in list(_bd.items()):
                        if not isinstance(_srec,dict): continue
                        for _f in ('event','away_link','home_link'):
                            if _srec.get(_f) and _stale_carryover({'betmgm':'BetMGM','betrivers':'BetRivers'}.get(_sb,_sb),_srec[_f],game):
                                _srec[_f]=None
                    continue
                _name={'draftkings':'DraftKings','fanduel':'FanDuel','espnbet':'theScore','hardrockbet':'Hard Rock','betmgm':'BetMGM','betrivers':'BetRivers'}.get(_bn,_bn)
                for _f in ('event','away_link','home_link'):
                    if _bd.get(_f) and _stale_carryover(_name, _bd[_f], game):
                        _bd[_f]=None
        return _b
    com=(game or {}).get('commence')
    for c,b in cands:
        if com and c and c[:16]==com[:16]:
            if isinstance(b,dict):
                for _bn,_bd in list(b.items()):
                    if not isinstance(_bd,dict): continue
                    _name={'draftkings':'DraftKings','fanduel':'FanDuel','espnbet':'theScore','hardrockbet':'Hard Rock','betmgm':'BetMGM','betrivers':'BetRivers'}.get(_bn,_bn)
                    for _f in ('event','away_link','home_link'):
                        if _bd.get(_f) and _stale_carryover(_name,_bd[_f],game): _bd[_f]=None
            return b
    print(f"DOUBLEHEADER WARNING: {game.get('away')} @ {game.get('home')} has {len(cands)} market entries, no commence match ({com!r}); book chips suppressed", file=sys.stderr)
    return {}

_LINKCACHE={}
try: RETIRED=json.load(open('retired_links.json'))
except Exception: RETIRED={}
def _link_alive(url):
    # J-110 (Sep 26): pre-publish tap pass - only a clear 404 kills a link; bot-blocks (403/429)
    # and network errors keep the chip (never drop on ambiguous evidence). Bot-blocked hosts
    # (DK Predictions 403s datacenter IPs) can't be tap-checked from the build host: a verified
    # 404 from a real-browser tap pass lands in retired_links.json and retires the link here.
    if not url or '{state}' in url: return True
    if url in RETIRED: return False
    if url in _LINKCACHE: return _LINKCACHE[url]
    ok=True
    try:
        import urllib.request
        if 'polymarket.us' in url or 'polymarket.com' in url:
            # 9/27 swamp catch: polymarket.us soft-404s - HTTP 200 with OG title "Page not found".
            # Status alone proves nothing on this host; verify page content.
            req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
            with urllib.request.urlopen(req,timeout=10) as r: body=r.read(1200000).decode('utf-8','ignore')  # soft-404 marker sits ~466KB in - past any small cap
            import re as _re2
            _og=_re2.search(r'og:title[^>]*content="([^"]*)"',body)
            # .us soft-404: og:title "Page not found | Polymarket". Good .com pages carry the raw
            # string inside the JS bundle, so ONLY the OG title is evidence (9/27 .com restore).
            ok=(_og is not None and 'Page not found' not in _og.group(1))
        else:
            req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'},method='HEAD')
            with urllib.request.urlopen(req,timeout=8) as r: ok=(r.status!=404)
    except Exception as e:
        if '404' in str(e): ok=False
    _LINKCACHE[url]=ok
    return ok

_KALEVT={}
def kal_market(tick, team_display):
    # Returns (market_suffix, cents) for the picked team's market under the event.
    # Sep 26 gate catch: data-kalside must carry the exact market-ticker suffix (TOR/SEA/HOU/PSU) -
    # a display name ("Penn St.") builds a not_found endpoint and the live tick dies silently.
    if not tick: return ('',None)
    if tick not in _KALEVT:
        try:
            import urllib.request
            req=urllib.request.Request(f'https://api.elections.kalshi.com/trade-api/v2/markets?event_ticker={tick}&limit=100',headers={'User-Agent':'Mozilla/5.0'})
            with urllib.request.urlopen(req,timeout=8) as r: _KALEVT[tick]=json.load(r).get('markets',[])
        except Exception: _KALEVT[tick]=[]
    td=(team_display or '').lower().replace('.','').strip()
    for m in _KALEVT[tick]:
        mt=(m.get('ticker') or '')
        sfx=mt.rsplit('-',1)[-1]
        title=((m.get('title') or '')+' '+(m.get('subtitle') or '')).lower().replace('.','')
        if td and (td in title or td.replace(' ','')==sfx.lower()):
            try:
                d=float(m.get('yes_ask_dollars') or 0)
            except Exception: d=0
            return (sfx, round(d*100) if 0<d<=1 else None)
    return ('',None)

# Explicit-market Kalshi picks (Oct 2: an Under 6.5 is the NO side of "Over 6.5 goals" - the team match
# above can only price a YES ask, and a total has no team text). A kalshi block that names its side,
# {ticker: <full market ticker>, side: 'yes'|'no'}, prices that exact market from that side's ask on
# every surface: chip label, data-cents, ship ceiling, game page rows and the client tick (data-kalpx).
# The path is keyed on 'side': build_manifest.py has written kalshi.ticker WITHOUT a side on every carded
# pick since Sep 29, and those picks keep the team-matched path byte-for-byte.
_KAL_TICKER_RE=re.compile(r'[A-Z0-9][A-Z0-9._]*(?:-[A-Z0-9._]+)+')
_KAL_EVENT_RE=re.compile(r'[A-Z0-9][A-Z0-9._]*-[A-Z0-9._]+')  # an event ticker: series + one event segment
def _kal_explicit(kb):
    """(market_ticker, 'yes'|'no') for a kalshi block that names its side, else None. A side without a
    full market ticker, or a side other than yes/no, fails the build (exit 3): never price a guessed side."""
    if not isinstance(kb,dict) or kb.get('side') is None: return None
    side=str(kb.get('side')).strip().lower()
    tick=str(kb.get('ticker') or '').strip().upper()
    if side not in ('yes','no') or not _KAL_TICKER_RE.fullmatch(tick):
        print(f"BUILD FAILED: kalshi block side {kb.get('side')!r} ticker {kb.get('ticker')!r} - an explicit side needs side yes|no and the full market ticker", file=sys.stderr)
        sys.exit(3)
    # the chip links kalshi.url and the price comes from kalshi.ticker: the ticker must be a market of the
    # url's event, or the chip would open one market while wearing another market's price. The url must end
    # at the event itself (SERIES-EVENT, one dash): a series page (.../kxnhltotal) names no event and would
    # admit any game's market of that series; a market-level url is not an event either.
    ev=str(kb.get('url') or '').rstrip('/').split('/')[-1].upper()
    if not (_KAL_EVENT_RE.fullmatch(ev) and tick.startswith(ev+'-')):
        print(f"BUILD FAILED: kalshi ticker {tick} is not a market of the url's event {ev or '(none)'} ({kb.get('url')!r}) - an explicit side prices the market its chip links", file=sys.stderr)
        sys.exit(3)
    return (tick, side)
_KALMKT={}
def _kal_ask(m, side):
    # one side's ask in cents from a Kalshi market object; a missing, zero or out-of-range ask is None
    try: d=float(m.get(f'{side}_ask_dollars') or 0)
    except Exception: d=0
    return round(d*100) if 0<d<=1 else None
def kal_market_side(ticker, side):
    # Returns (market_suffix, cents) for exactly this market: the picked side's ask (no_ask_dollars for a
    # NO pick, yes_ask_dollars for YES). A missing or zero ask is unresolved, the same as kal_market.
    if ticker not in _KALMKT:
        try:
            import urllib.request
            req=urllib.request.Request(f'https://api.elections.kalshi.com/trade-api/v2/markets/{ticker}',headers={'User-Agent':'Mozilla/5.0'})
            with urllib.request.urlopen(req,timeout=8) as r: _KALMKT[ticker]=json.load(r).get('market') or {}
        except Exception: _KALMKT[ticker]={}
    m=_KALMKT[ticker]
    if str(m.get('ticker') or '').upper()!=ticker: return ('',None)
    return (ticker.rsplit('-',1)[-1], _kal_ask(m, side))
# Side vs lock sanity. kalshi.cents is the lock: the picked side's ask when the card locked. A side swapped in
# the data (lock read off YES, side says NO) or a pick bound to the wrong market would otherwise ship that
# market's price under the lock. Two kinds of check:
#  - the side and the market binding (_kal_bind_market below) read only the market's own text and identifiers,
#    so they run on every build that could ship a card that has not been published: the pre-game publish, an
#    approved publish of a game already under way (a late post), a refresh build and an in-play rebuild. Only a
#    settled pick and a display-only rebuild of the published card (its hash is shipped_pick_hash.txt, which only an
#    RP_PUBLISH=1 build writes, and its kalshi ticker, side and url are in that hash: it was bound when it
#    shipped) skip them. A market that no longer resolves has no text to read, but its ticker still names its
#    class, day and game (_kal_bind_event), and those are bound before it takes the pinned snapshot path; a late
#    post of a pick with no pin in the ledger whose market does not resolve is refused (third review, Oct 6);
#  - a binding that cannot be read, as opposed to one read and wrong (ESPN unreachable for the league, so no team
#    code; Kalshi's event listing unreadable for a moneyline NO), raises _KalUnread once every check that can be
#    read has passed. A publish (pre-game, or a late post of a new pick) and a pre-game refresh hold on it as on
#    any failed binding; an in-play rebuild that is not a late post of a new pick prices it as it prices a market
#    that no longer resolves there, from the pinned pre-game snapshot (main's in-play degrade), never a live ask;
#  - the lock checks compare live asks with the lock, so they run at the pre-game publish only: an in-play ask is
#    not an entry price, and a refresh never re-gates a shipped pick's price.
# The side checks:
#  - a total on a market whose title/subtitle names one direction ("Over 6.5 goals") must take YES for that
#    direction and NO for the other (an Under on an Over market is NO); a title naming neither or both
#    directions is not read;
#  - a moneyline or spread is bound to its team the same way: the market's own code (the ticker suffix, NYY or
#    LAC) as ESPN's abbreviation of exactly one of the two teams, else the YES text (yes_sub_title) naming one
#    of them (_kal_yes_team). YES on the picked team's market, NO
#    on the opponent's; a moneyline NO also needs a two-way event (NO on one side of a three-way market is not
#    the other side's win). The lock checks below cannot see a swap on a near-even market (Toronto declared NO
#    on its own 51/50 market sits on the lock), so a market whose YES names both teams, or neither while its
#    code fits neither or both, fails rather than ship unbound;
#  - the picked side's live ask must sit within _KAL_LOCK_TOL of the lock, and the other side's ask must not
#    sit closer to the lock than the picked side's (the swapped-side signature on a market away from 50/50).
# 6c: the ship ceiling in chips() refuses an ask above gate_cents (build_manifest writes gate_cents = the
# lock), so this mostly bounds a move in the pick's favour. A publish runs minutes after its lock, and a
# liquid market moves a few cents in that window; a neighbouring line of the same event (Over 5.5 vs Over
# 6.5) or the other side of a market priced away from 50/50 sits well beyond 6c of a lock read off the right
# market. A move past 6c means the lock no longer describes the market: re-lock the card rather than publish
# the stale number. The lock checks only see a lock and a ticker that disagree: a ticker and a lock both read
# off the wrong market agree with each other, which is what the market binding below (_kal_bind_market) is for.
_KAL_LOCK_TOL=6
def _kal_words(s):
    return set(re.sub(r'[^a-z0-9]+',' ',str(s or '').lower()).split())
def _kal_yes_team(p, m, kx):
    """('picked' | 'opp' | None, why, both): which team of the pick's game the market's YES names, why it is None.
    The market's own code reads first: its ticker suffix without a line's digits (LAC, HOU2 -> HOU) fitting exactly
    one of the two teams (_kal_code_fits). With ESPN's abbreviation of both teams that code is the market's identity
    and decides, whatever words its YES text shares with the other team's name: Kalshi names every LA team
    'Los Angeles X', so 'Los Angeles C' (LAC) shares 'los angeles' with ESPN's 'Los Angeles Lakers' and no word with
    its 'LA Clippers' (third review, Oct 6: the Clippers' market read as the Lakers'). Otherwise the YES text reads:
    only words one team's name has and the other's lacks count (Chicago White Sox vs Chicago Cubs: white/sox vs
    cubs), and a code spelt from a name (a team ESPN gives no abbreviation) must agree with them. kalshi.team is part
    of the block being checked, so it never decides: a block read whole off the opponent's market names the
    opponent there too (Oct 6 review). A YES naming both teams, a code and text reading different teams, or neither
    readable is None (not bound); both is True only for a YES text naming both teams (read, never a source missing)."""
    g=p.get('game') or {}; side=p.get('side')
    if side not in ('away','home'): return None,'names neither team of the pick or both',False
    pick,opp=g.get(side) or '',g.get('home' if side=='away' else 'away') or ''
    ytxt=m.get('yes_sub_title') or m.get('subtitle') or m.get('title') or ''
    yw=_kal_words(ytxt)
    pw={w for w in _kal_words(pick)-_kal_words(opp) if len(w)>2}
    ow={w for w in _kal_words(opp)-_kal_words(pick) if len(w)>2}
    hp,ho=bool(pw&yw),bool(ow&yw)
    if hp and ho: return None,'names neither team of the pick or both',True
    by_text=('picked' if hp else 'opp') if hp!=ho else None
    sc=re.sub(r'\d+$','',kx[0].rsplit('-',1)[-1])
    lg=p.get('espn_league') or ''
    fp,fo=(bool(sc) and _kal_code_fits(sc,pick,lg)),(bool(sc) and _kal_code_fits(sc,opp,lg))
    by_code=('picked' if fp else 'opp') if fp!=fo else None
    if by_code and _kal_espn_abbr(lg,pick) and _kal_espn_abbr(lg,opp): return by_code,'',False
    if by_code and by_text and by_code!=by_text:
        return None,f"reads as the {'picked team' if by_text=='picked' else 'opponent'} and its code {sc} as the {'picked team' if by_code=='picked' else 'opponent'}",False
    return (by_code or by_text),('' if (by_code or by_text) else 'names neither team of the pick or both'),False
def _kal_two_way(ev, tick):
    # the event's market listing (same read and cache as kal_market): exactly two markets, this one of them. The
    # listing of an event whose market resolved names at least that market: an empty one was not read.
    if ev not in _KALEVT:
        try:
            import urllib.request
            req=urllib.request.Request(f'https://api.elections.kalshi.com/trade-api/v2/markets?event_ticker={ev}&limit=100',headers={'User-Agent':'Mozilla/5.0'})
            with urllib.request.urlopen(req,timeout=8) as r: _KALEVT[ev]=json.load(r).get('markets',[])
        except Exception: _KALEVT[ev]=[]
    ts={str(x.get('ticker') or '').upper() for x in _KALEVT[ev] if str(x.get('ticker') or '').upper().startswith(ev+'-')}
    return len(ts)==2 and tick in ts, len(ts)
class _KalUnread(Exception):
    # a binding that could not be read (a source unreachable), raised after every check that could be read passed
    pass
def _kal_publish_check(p, kx, kc, price=True):
    # price=False (refresh, in-play and late-post builds): the side and market binding only, no lock checks. A
    # failure read off the data exits 3 where it is found; one that could not be read is collected and raised as
    # _KalUnread at the end, once everything readable has passed (chips() decides whether it holds or degrades).
    name=p.get('name'); m=_KALMKT.get(kx[0]) or {}; who=None; unread=[]
    if _pick_mclass(p) in ('ml','spread'):
        who,_why,_both=_kal_yes_team(p,m,kx)
        _ytxt=m.get('yes_sub_title') or m.get('subtitle') or m.get('title') or ''
        if who is None:
            _msg=f"{name} - the YES of {kx[0]} ({_ytxt!r}) {_why}, so side {kx[1]} cannot be bound to the picked team; a near-even swap would pass the lock checks"
            _g=p.get('game') or {}
            if _both or not _kal_abbr_unread(p.get('espn_league') or '',_g.get('away'),_g.get('home')):
                print(f"BUILD FAILED: {_msg}", file=sys.stderr)
                sys.exit(3)
            unread.append(_msg)  # ESPN unreachable: the code could not be read as either team's
        else:
            need='yes' if who=='picked' else 'no'
            if kx[1]!=need:
                print(f"BUILD FAILED: {name} - the YES of {kx[0]} is {_ytxt!r}, the {'picked team' if who=='picked' else 'opponent'}: its side is {need}, the kalshi block says {kx[1]}", file=sys.stderr)
                sys.exit(3)
            if need=='no' and _pick_mclass(p)=='ml':
                _ev=str((p.get('kalshi') or {}).get('url') or '').rstrip('/').split('/')[-1].upper()  # the event (_kal_explicit bound the ticker to it)
                ok,n=_kal_two_way(_ev,kx[0])
                if not ok:
                    _msg=f"{name} - NO on {kx[0]} is the picked team's win only on a two-way event; {_ev} lists {n} market(s)"
                    if n:
                        print(f"BUILD FAILED: {_msg}", file=sys.stderr)
                        sys.exit(3)
                    unread.append(_msg+' (the event listing could not be read)')
    if _pick_mclass(p)=='total':
        want=str(p.get('side') or '').strip().lower()
        if want not in ('over','under'): want=(str(name or '').split() or [''])[0].lower()
        dirs={w.lower() for f in ('title','subtitle','yes_sub_title') for w in re.findall(r'\b(over|under)\b',str(m.get(f) or ''),re.I)}
        if want in ('over','under') and len(dirs)==1:
            need='yes' if want in dirs else 'no'
            if kx[1]!=need:
                print(f"BUILD FAILED: {name} is the {want} on {kx[0]}, whose YES is the {next(iter(dirs))} - its side is {need}, the kalshi block says {kx[1]}", file=sys.stderr)
                sys.exit(3)
    lock=(p.get('kalshi') or {}).get('cents')
    if price and not (isinstance(lock,bool) or not isinstance(lock,(int,float))):
        if abs(kc-lock)>_KAL_LOCK_TOL:
            print(f"BUILD FAILED: {name} Kalshi {kx[1].upper()} ask {kc}c on {kx[0]} is {abs(kc-lock):g}c from the {lock:g}c lock (tolerance {_KAL_LOCK_TOL}c) - wrong market or a stale lock, re-lock before publishing", file=sys.stderr)
            sys.exit(3)
        opp='yes' if kx[1]=='no' else 'no'
        oc=_kal_ask(m,opp)
        if oc is not None and abs(oc-lock)<abs(kc-lock):
            print(f"BUILD FAILED: {name} {opp.upper()} ask {oc}c on {kx[0]} is closer to the {lock:g}c lock than the picked {kx[1].upper()} ask {kc}c - the lock reads like the {opp.upper()} side, check kalshi.side", file=sys.stderr)
            sys.exit(3)
    # a pick without a lock still gets its market bound (the lock checks above need one, the binding does not)
    unread+=_kal_bind_market(p,kx,m,who)
    if unread: raise _KalUnread(unread[0])
# Market binding (Oct 6 review; the caller runs it wherever the side checks run, see above). The side and lock
# checks compare the declared side and the lock with the market the ticker names; a ticker AND a lock both read
# off the wrong market (another line, another game or day, a run-line market for a moneyline, another player's
# prop) agree with each other and pass, and the card would ship that market's price and link. So the market
# itself is bound to the pick, from Kalshi's own identifiers and text:
#  - class: the series names the pick's market class (GAME, FIGHT or MATCH a moneyline, SPREAD a spread, TOTAL a
#    total; any other series is a prop market);
#  - game: the event segment is DATE[HHMM]CODE (26OCT02STLDAL, 26OCT031830NYYTB). DATE is the game's Eastern date
#    (or its Pacific one); an Eastern start time, when the event carries one (MLB), sits within 90 minutes of the
#    commence, so a doubleheader's other game or the same teams' next game never binds. CODE is the two teams'
#    codes in either order (a fight is coded home-first). A team that ESPN gives an abbreviation binds only as
#    that abbreviation or its Kalshi alias (STL, CWS for ESPN's CHW, UTA for ESPN's UTAH): spelt from names, codes
#    collide across one night's slate (BOS spells Buffalo Sabres, CAR Calgary Flames, COL Columbus, TB Toronto
#    Blue Jays), so a total read off another game would bind (second review). A code is spelt from the name
#    (first letter at a word start, the rest in order) only for a team ESPN gives none (a fighter), and only for
#    a moneyline or spread, whose YES text binds the team as well; a total's or a prop's event code is its only
#    binding to the game, so without ESPN's abbreviation of both teams it fails;
#  - line: the YES text's own line ('over 1.5', 'Over 6.5'; an N+ market is over N-0.5) is the pick's line. A
#    spread's YES on the picked team ('Houston wins by over 1.5') is that pick at -X, on the opponent at +X;
#  - a prop: an N+ (or over) market's YES is the over and an under market's YES the under; the market names the
#    pick's player, and its stat is the pick's stat exactly: the words after the market's line ('2+ passing
#    touchdowns') are the words after the pick's ('Over 1.5 passing touchdowns'), every word of each in the other,
#    'total' among them (third review, Oct 6: 'touchdowns' bound '2+ passing touchdowns', 'runs' '1+ home runs',
#    'total bases' '2+ stolen bases', 'points' '50+ points + rebounds + assists', 'goals' '2+ shots on goal'). The
#    player is named in full ('Matthew Tkachuk'), or by his initial in the text ('M. Tkachuk') with the ticker's
#    player segment his initial and surname (FLAMTKACHUK19): a surname alone binds a same-surname teammate's or
#    opponent's market (Brady for Matthew Tkachuk, Luke for Jack Hughes).
# Anything that cannot be read fails (exit 3) rather than ship unbound. Picks without a side never reach this. The
# one exception is a source this build cannot reach (ESPN for a team code): the binding returns it as unread (see
# _KalUnread above) after every other check has passed. The class, day and game read off the ticker alone
# (_kal_bind_event), so they bind a market that no longer resolves as well.
_KAL_ABBR_ALIAS={'CHW':'CWS','ARI':'AZ'}  # ESPN code -> Kalshi code, every league (core/kalshi_bind.py ALIAS)
# ESPN code -> Kalshi code within one league, as Kalshi's own event tickers code those teams (UTACBJ, INDWAS,
# JACCIN, OKCSAS, PHINYK, TEXOKLA, SCARFLA, FLAMIZZ, ARKTXAM, PSUNW, STLLAG, MIADCU, NYRBSD, JVSTKENN). An alias only ever
# admits one more code for that one team; a code missing here fails closed until it is added.
_KAL_LG_ALIAS={'hockey/nhl':{'UTAH':'UTA'},'football/nfl':{'WSH':'WAS','JAX':'JAC'},'basketball/nba':{'SA':'SAS','NY':'NYK'},
               'football/college-football':{'TAM':'TXAM','MIZ':'MIZZ','OU':'OKLA','SC':'SCAR','NU':'NW','JXST':'JVST'},
               'soccer/usa.1':{'LA':'LAG','DC':'DCU','NY':'NYRB'}}
_KAL_TEAMS={}
def _kal_teams(lg):
    # ESPN's team listing rows for a league (read once per build; [] when it lists none or cannot be read)
    if lg not in _KAL_TEAMS:
        try: _KAL_TEAMS[lg]=_espn_get('https://site.api.espn.com/apis/site/v2/sports/%s/teams?limit=1000'%lg)
        except Exception: _KAL_TEAMS[lg]={}
    try: return [(r.get('team') or {}) for r in ((((_KAL_TEAMS[lg] or {}).get('sports') or [{}])[0].get('leagues') or [{}])[0].get('teams') or [])]
    except (AttributeError, IndexError, TypeError): return []
def _kal_espn_abbr(lg, team):
    # ESPN's abbreviation of a team (letters only, TA&M -> TAM): the card's scoreboard meta first (TEAM_META), then
    # ESPN's team listing for the league (one exact displayName), '' when ESPN gives none (fighters, ESPN down)
    ea=str((_meta_for(lg,team) or {}).get('abbr') or '')
    if not ea and lg and team:
        hit=[t for t in _kal_teams(lg) if str(t.get('displayName') or '').casefold().strip()==team.casefold().strip()]
        if len(hit)==1: ea=str(hit[0].get('abbreviation') or '')
    return re.sub(r'[^A-Z]','',ea.upper())
def _kal_abbr_unread(lg, *teams):
    # True when a team's code could not be read because ESPN could not be read for the league at all on this build:
    # no scoreboard meta (TEAM_META) for the league and no team listing. ESPN read and silent on a team (a fighter, a
    # name it spells otherwise) is an answer, not unread.
    return bool(lg) and any(t and not _kal_espn_abbr(lg,t) for t in teams) and not any(l==lg for (l,_n) in TEAM_META) and not _kal_teams(lg)
_KAL_TIME_TOL=90*60
# filler a stat phrase carries beside its stat ('total' is a stat word: total bases is not stolen bases)
_KAL_STAT_SKIP={'over','under','the','and','player','anytime','plus','more'}
# a stat's common short forms, spelt out on both sides before they are compared (the props card writes 'passing
# TDs'); each names exactly one stat, so spelling it out never makes two stats equal
_KAL_STAT_ABBR={'td':'touchdowns','tds':'touchdowns','hr':'home runs','hrs':'home runs','sog':'shots on goal','pts':'points',
                'reb':'rebounds','rebs':'rebounds','ast':'assists','asts':'assists','yd':'yards','yds':'yards'}
def _kal_stat_words(s):
    # a stat phrase's words, singular ('2+ shots on goal' -> shot, goal): cut only at a question's end or an opponent
    # tail ('vs CWS'), short forms spelt out, filler and one- or two-letter words dropped. Every other word counts, so
    # a qualifier ('in the first half', '(incl. OT)', ', 1+ RBI') is another stat and never binds the plain one
    s=re.split(r'\?|\b(?:vs|versus)\b',_kal_norm(s),maxsplit=1,flags=re.I)[0]
    ws=[x for w in _kal_nwords(s) for x in _KAL_STAT_ABBR.get(w,w).split()]
    return {w.rstrip('s') for w in ws if len(w)>2 and w not in _KAL_STAT_SKIP}
def _kal_mkt_stat(m):
    # the stat a market's line counts: the words after its line token ('Matthew Stafford: 2+ passing touchdowns' ->
    # passing, touchdown), field by field and pattern by pattern in _kal_mkt_line's order; the first that names one
    for f in ('yes_sub_title','title','subtitle'):
        t=_kal_norm(m.get(f) or '')
        for pat in (r'\b(?:over|under)\s+\d+(?:\.\d+)?',r'(?<![\d.])\d+\s*(?:\+|or more\b)',r'(?<![\d.])\d+\s*or (?:fewer|less)\b'):
            x=re.search(pat,t,re.I)
            if x:
                w=_kal_stat_words(t[x.end():])
                if w: return w
                break
    return set()
def _kal_norm(s):
    import unicodedata
    return unicodedata.normalize('NFKD',str(s or '')).encode('ascii','ignore').decode()
def _kal_nwords(s):
    return re.sub(r'[^a-z0-9]+',' ',_kal_norm(s).lower()).split()
def _kal_series_class(series):
    s=series.upper()
    if 'SPREAD' in s: return 'spread'
    if 'TOTAL' in s: return 'total'
    if any(t in s for t in ('GAME','FIGHT','MATCH')): return 'ml'
    return 'prop'
def _kal_code_fits(code, team, lg, spell=True):
    # one team code of an event (STL, CWS, PSU) against one team name. A team ESPN gives an abbreviation fits only
    # that abbreviation or its Kalshi alias; a team ESPN gives none fits a code spelt from its name (its first
    # letter at a word start, every later letter in order after it), and only when spell (moneyline, spread)
    ea=_kal_espn_abbr(lg,team)
    if ea: return code in (ea,_KAL_ABBR_ALIAS.get(ea),(_KAL_LG_ALIAS.get(lg) or {}).get(ea))
    if not (spell and code): return False
    words=re.sub(r'[^A-Z]+',' ',_kal_norm(team).upper()).split()
    s=''.join(words); starts=[]; n=0
    for w in words: starts.append(n); n+=len(w)
    for st in starts:
        if s[st]!=code[0]: continue
        j=st+1
        for ch in code[1:]:
            j=s.find(ch,j)
            if j<0: break
            j+=1
        else: return True
    return False
def _kal_game_fits(code, g, lg, spell=True):
    a,h=g.get('away') or '',g.get('home') or ''
    if not (a and h): return False
    f=lambda c,t:_kal_code_fits(c,t,lg,spell)
    for i in range(2,len(code)-1):
        x,y=code[:i],code[i:]
        if (f(x,a) and f(y,h)) or (f(x,h) and f(y,a)): return True
    return False
def _kal_player_named(player, txt, tick):
    # the market names the pick's player: every word of his name in its text, or (a text that shortens his first
    # name, 'M. Tkachuk') his surname there after a word with his initial, and the ticker's player segment (its
    # suffix's letters: FLAMTKACHUK19 -> FLAMTKACHUK) ending in his initial and surname
    pw=[w for w in _kal_nwords(player) if w not in ('jr','sr','ii','iii','iv')]
    tw=_kal_nwords(txt)
    if not pw or pw[-1] not in tw: return False
    if all(w in tw for w in pw): return True
    j=tw.index(pw[-1])
    seg=re.sub(r'[^A-Z]','',tick.rsplit('-',1)[-1].upper())
    return j>0 and tw[j-1][0]==pw[0][0] and (seg.endswith((pw[0][0]+pw[-1]).upper()) or seg.endswith((pw[0][0]+''.join(pw[1:])).upper()))
def _kal_when_fits(tok, hhmm, commence):
    import datetime as _dk
    from zoneinfo import ZoneInfo
    try:
        c=_dk.datetime.fromisoformat(str(commence or '').replace('Z','+00:00'))
        if c.tzinfo is None: c=c.replace(tzinfo=_dk.timezone.utc)
        d=_dk.datetime.strptime(tok,'%y%b%d')
        et=ZoneInfo('America/New_York')
        if hhmm: return abs((d.replace(hour=int(hhmm[:2]),minute=int(hhmm[2:]),tzinfo=et)-c).total_seconds())<=_KAL_TIME_TOL
        return d.date() in (c.astimezone(et).date(),c.astimezone(ZoneInfo('America/Los_Angeles')).date())
    except (ValueError, TypeError): return False
def _kal_mkt_line(m):
    # (line, text) the market states: 'over X' / 'under X' is X, 'N+' / 'N or more' is N-0.5, 'N or fewer' N+0.5;
    # the YES text (yes_sub_title) first, then the title and subtitle. (None, YES text) when none states one.
    for f in ('yes_sub_title','title','subtitle'):
        t=str(m.get(f) or '')
        x=re.search(r'\b(?:over|under)\s+(\d+(?:\.\d+)?)',t,re.I)
        if x: return float(x.group(1)),t
        x=re.search(r'(?<![\d.])(\d+)\s*(?:\+|or more\b)',t,re.I)
        if x: return int(x.group(1))-0.5,t
        x=re.search(r'(?<![\d.])(\d+)\s*or (?:fewer|less)\b',t,re.I)
        if x: return int(x.group(1))+0.5,t
    return None,(m.get('yes_sub_title') or m.get('subtitle') or m.get('title') or '')
def _kal_bind_event(p, kx, defer=False):
    # The binding read off the ticker alone: the series' class, the event's date (and start) and its game code. A
    # failure read off the data exits 3. A game code that cannot be read because ESPN cannot be reached for the
    # league (_kal_abbr_unread) is unread: returned when defer (the caller goes on and raises it last), else raised.
    name=p.get('name'); tick=kx[0]; mc=_pick_mclass(p)
    series=tick.split('-',1)[0]
    sc=_kal_series_class(series)
    if sc!=mc:
        print(f"BUILD FAILED: {name} is a {mc} pick and {tick} is a {sc} market (series {series}) - an explicit side prices the pick's own market", file=sys.stderr)
        sys.exit(3)
    ev='-'.join(tick.split('-')[:2])  # _kal_explicit bound the ticker to the url's SERIES-EVENT
    g=p.get('game') or {}; lg=p.get('espn_league') or ''
    em=re.fullmatch(r'(\d{2}[A-Z]{3}\d{2})(\d{4})?([A-Z]+)',ev.split('-')[-1])
    if not em:
        print(f"BUILD FAILED: {name} - event {ev} carries no date and game code (DATE[HHMM]CODE) to bind the pick's game to", file=sys.stderr)
        sys.exit(3)
    tok,hhmm,code=em.groups()
    if not _kal_when_fits(tok,hhmm,g.get('commence')):
        print(f"BUILD FAILED: {name} - event {ev} is dated {tok}{' '+hhmm+' ET' if hhmm else ''}, the pick's game starts {g.get('commence') or '(no commence)'} - another day's or another game's market", file=sys.stderr)
        sys.exit(3)
    spell=mc in ('ml','spread')  # their YES text binds the team as well; a total's or a prop's code is its only game binding
    msg=None
    if not spell:
        miss=[t for t in (g.get('away'),g.get('home')) if t and not _kal_espn_abbr(lg,t)]
        if miss:
            msg=f"{name} - ESPN gives no abbreviation for {' or '.join(miss)} ({lg or 'no league'}), and a {mc}'s event code is its only binding to its game: {ev} cannot be bound"
    if msg is None and not _kal_game_fits(code,g,lg,spell):
        msg=f"{name} - event {ev} is game {code}, not {g.get('away') or '?'} at {g.get('home') or '?'}"
    if msg is None: return None
    if not _kal_abbr_unread(lg,g.get('away'),g.get('home')):
        print(f"BUILD FAILED: {msg}", file=sys.stderr)
        sys.exit(3)
    if defer: return msg
    raise _KalUnread(msg)
def _kal_bind_market(p, kx, m, who):
    # the whole market binding; returns the unread failures (empty when bound), every failure read off the data exits 3
    name=p.get('name'); tick,side=kx; mc=_pick_mclass(p)
    unread=[u for u in (_kal_bind_event(p,kx,defer=True),) if u]
    txt=' | '.join(str(m.get(f)) for f in ('yes_sub_title','title','subtitle') if m.get(f))
    if mc=='prop':
        if not _kal_player_named(p.get('player'),txt,tick):
            print(f"BUILD FAILED: {name} - {tick} does not name the pick's player {p.get('player')!r} (its market reads {txt!r})", file=sys.stderr)
            sys.exit(3)
        # the pick's stat is the market's stat exactly (the player's own name is neither's stat)
        x=re.search(r'[+-]?\d+(?:\.\d+)?\s+(.+)$',str(name or ''))
        own={w.rstrip('s') for w in _kal_nwords(p.get('player'))}
        ps=_kal_stat_words(x.group(1) if x else '')-own
        ms=_kal_mkt_stat(m)-own
        miss=sorted(ps-ms)
        if not ps or miss:
            print(f"BUILD FAILED: {name} - {tick} does not name the pick's stat ({', '.join(miss) if ps else 'the pick names none'}) - its market reads {txt!r}", file=sys.stderr)
            sys.exit(3)
        if ms!=ps:
            print(f"BUILD FAILED: {name} - {tick} counts another stat ({' '.join(sorted(ms))}) than the pick's ({' '.join(sorted(ps))}) - its market reads {txt!r}", file=sys.stderr)
            sys.exit(3)
    if mc in ('spread','total','prop'):
        pl=_pick_line(p); ml,lt=_kal_mkt_line(m)
        fmt=(lambda v:f'{v:+g}') if mc=='spread' else (lambda v:f'{v:g}')
        if pl is None:
            print(f"BUILD FAILED: {name} - the pick has no line to bind {tick} to", file=sys.stderr)
            sys.exit(3)
        if ml is None:
            print(f"BUILD FAILED: {name} - the line of {tick} cannot be read from its market ({lt!r}), so it cannot be bound to the pick's {fmt(pl)}", file=sys.stderr)
            sys.exit(3)
        want=(-ml if who=='picked' else ml) if mc=='spread' else ml
        if mc=='spread' and who is None:
            pass  # reached only with the side unread (_kal_publish_check exits on any side read and unbound, and raises this one)
        elif abs(pl-want)>1e-9:
            if mc=='spread':
                print(f"BUILD FAILED: {name} - the YES of {tick} is {lt!r}, the {'picked team' if who=='picked' else 'opponent'} by over {ml:g}: it binds the pick at {want:+g}, the pick's line is {pl:+g}", file=sys.stderr)
            else:
                print(f"BUILD FAILED: {name} - the YES of {tick} is {lt!r}, line {ml:g}: the pick's line is {pl:g}", file=sys.stderr)
            sys.exit(3)
    if mc=='prop':
        want=str(p.get('side') or '').strip().lower()
        if want not in ('over','under'): want=next((w for w in _kal_nwords(name) if w in ('over','under')),'')
        t=' '.join(str(m.get(f) or '') for f in ('yes_sub_title','title','subtitle'))
        ov=bool(re.search(r'\d\s*\+|\bor more\b|\bover\b|\bat least\b',t,re.I)); un=bool(re.search(r'\bunder\b|\bor (?:fewer|less)\b',t,re.I))
        if want not in ('over','under') or ov==un:
            print(f"BUILD FAILED: {name} - {'the pick names no over/under' if want not in ('over','under') else 'the YES of '+tick+' ('+repr(txt)+') names no single direction'}, so side {side} cannot be bound", file=sys.stderr)
            sys.exit(3)
        ydir='over' if ov else 'under'; need='yes' if want==ydir else 'no'
        if side!=need:
            print(f"BUILD FAILED: {name} is the {want} on {tick}, whose YES is the {ydir} - its side is {need}, the kalshi block says {side}", file=sys.stderr)
            sys.exit(3)
    return unread
def _kal_rec(kx):
    # canonical market record identity (event, market, side) of an explicit-market pick
    return (kx[0].rsplit('-',1)[0], kx[0], kx[1])
def _kal_tick_attrs(kx, tick, kside):
    # The client tick fetches /markets/<data-kalticker>-<data-kalside>. An explicit-market chip splits its
    # own full ticker so the pair rebuilds it exactly, and data-kalpx names the side it prices and settles.
    if kx:
        ev,sfx=kx[0].rsplit('-',1)
        return f' data-kalticker="{html.escape(ev)}" data-kalside="{html.escape(sfx)}" data-kalpx="{kx[1]}"'
    return f' data-kalticker="{tick}" data-kalside="{kside}"'
_KAL_EXPLICIT_CARD=any(_kal_explicit(_p.get('kalshi')) for _p in man.get('picks',[]))

def _finalize_chip_rows(out, records):
    """Select the best displayed survivor and range from its canonical price record."""
    values=[]
    for i, markup in enumerate(out):
        match=re.search(r'data-mr="(\d+)"', markup)
        if not match: continue
        index=int(match.group(1))
        if index>=len(records): continue
        record=records[index]
        if record.get('st')!='ok': continue
        value=(c2ml_int(record['c']) if record.get('c') is not None
               else record.get('ml'))
        if value is not None: values.append((i,value))
    winner=max(values,key=lambda row:row[1])[0] if values else None
    out=[re.sub(r'(?<=class="chip) best(?=[ "\'])','',markup).replace('>★ ', '>')
         for markup in out]
    if winner is not None:
        out[winner]=out[winner].replace('class="chip','class="chip best',1)
        out[winner]=re.sub(r'(<(?:a|span)\b[^>]*>)',r'\1★ ',out[winner],count=1)
    global LAST_PRICES
    LAST_PRICES=[v for _,v in values if abs(v)<=1500]
    return ''.join(out)


def _dingers_home_panel(tab_keys, mlb_entry):
    # One guest module shared by Home and Wooder, after the official league panels.
    # It self-hides on missing, empty or wrong-date data without hiding official picks.
    return '<div class="state" id="st-ding" data-home-league="1">'+mlb_entry+'</div>\n'
def _pick_line(p):
    # numeric line for spread/total picks, always the PICKED side's own number (what the page grades
    # with: pick-side margin + line). The manifest 'line' of a spread is the HOME spread (build_manifest,
    # st_card_candidates.adapt_alt, finals_watch, record_final.score_result), so an away-cover pick
    # 'Lynx +4' stored as line -4 reads +4. Without a manifest line, the line the pick name ends in
    # ('Aces -4.5', 'Under 38.5'), already side-relative, read by _name_line - the reader the spread-name
    # hold uses, so 'Yankees -0.5 F5' is never line 5 and a trailing price is never the line; None when
    # neither exists (no verdict).
    try:
        if p.get('line') is not None:
            ln=float(p['line'])
            return (0.0-ln) if (_pick_mclass(p)=='spread' and p.get('side')=='away') else ln  # 0.0-ln: a pick'em never reads -0
    except (TypeError, ValueError): return None
    nl=_name_line(p.get('name'))
    return float(nl) if nl is not None else None
def _ship_key(p):
    # shipped-ledger key: moneyline picks keep the game key; any other market class carries its
    # class and line so a spread/total/prop chip never inherits a moneyline link or price
    _g=p.get('game') or {}
    if not _g: return ''
    _k=f"{_g.get('away')}|{_g.get('home')}|{((_g.get('commence') or '') or '')[:10]}"
    _mc=_pick_mclass(p)
    return _k if _mc=='ml' else f"{_k}|{_mc}|{_pick_line(p)}"
def _kal_pin_key(p, kx=None):
    # shipped-ledger key of a pick's Kalshi pin. An explicit-side pick prices one exact market from one side,
    # so its pin carries that identity (market ticker + side) after _ship_key: two explicit props on one game
    # and line (two players' 1+ goals markets), or a ticker re-pointed after ship, never share or inherit a
    # slot. A pick without a side keeps _ship_key byte-for-byte (every ledger written to date).
    _k=_ship_key(p)
    return f"{_k}|{kx[0]}|{kx[1]}" if (kx and _k) else _k

def chips(p):
    star='\u2605 '
    _pr=[]
    _uw=_is_underway(p.get('game') or {})
    _mkt=_pick_mclass(p)  # keyed on market_class (build_manifest.py), legacy market:'spread' accepted
    _pl=_pick_line(p)
    _dm=f' data-market="{_mkt}"'  # sentinel Sep 26: the line-shop market guard reads this
    out=[]
    _SIDE=p.get('side','away')  # loop-scoped constant: set once, never rebound - a per-book branch mutating the pick side poisoned every later book's lookup (Sep 26: Kalshi rebound it, killing MGM/TSB chips for picks without ledger carryover)
    kw=p['name'].split()[0]
    _g=p.get('game') or {}
    _cm=_g.get('commence','')
    _eid=str(_g.get('eid') or '')
    _sk=_ship_key(p)
    def _sp_line_ok(e):
        # a spread quote binds to the card's line: a book quoting another point is another market
        try: return _pl is None or e.get('point') is None or abs(float(e['point'])-_pl)<1e-9
        except (TypeError, ValueError): return False
    _ph='last_pre_game' if _uw else 'pre_game'
    inst=game_instance(p.get('game'))
    inst=f' {inst}' if inst else ''
    for name,short in BOOKS:
        link=None; ml=None
        if p.get('market_class')=='prop':
            # Sep 29 prop seam: prop legs price chips from manifest prop_books {book: {over, under, link?}}
            # (native st_books keys). Price-only rows render as inert priced chips; books without a site
            # arm (offshore) are never emitted. Game-market prefill lookups do not apply to props.
            _PBK={'DraftKings':'draftkings','theScore':'espnbet','Hard Rock':'hardrockbet','BetMGM':'betmgm','BetRivers':'betrivers'}
            _pk=_PBK.get(name)
            if _pk:
                _e=((p.get('prop_books') or {}).get(_pk)) or {}
                _v=_e.get(p.get('side','over'))
                if _v is not None: ml=_v
                if _e.get('link'): link=_e['link']
        # game-market prefill prices moneyline and spread picks only: a total or prop pick never
        # reads the moneyline (or spread) book entries of its game
        pr=None
        if p.get('game') and _mkt=='ml':
            pr=sel_books(pre.get((p['game']['away'],p['game']['home'])), p.get('game'))
        elif p.get('game') and _mkt=='spread':
            pr=(sel_books(pre_sp.get((p['game']['away'],p['game']['home'])), p.get('game')) or {}).get('books')
        PKMAP={'FanDuel':'fanduel','DraftKings':'draftkings','theScore':'espnbet','Hard Rock':'hardrockbet'}  # U-GEO-003: feed still ships theScore lines under the legacy 'espnbet' key - ingested ONCE into the canonical TSB arm (never the ESPN identity)
        if pr and name in PKMAP:
            pk=PKMAP[name]
            if _mkt=='spread':
                e=(pr.get(pk) or {}).get(_SIDE) or {}
                if not _sp_line_ok(e): e={}
                if e.get('link'): link=e['link']
                if e.get('price') is not None: ml=e['price']
            else:
                pl=(pr.get(pk) or {}).get(f"{_SIDE}_link")
                if pl: link=pl
                if p.get('event_mode'):
                    ev=(pr.get(pk) or {}).get('event')
                    if ev: link=ev
                pm=(pr.get(pk) or {}).get(f"{_SIDE}_ml")
                if pm is not None: ml=pm
        if name in ('BetMGM','BetRivers') and _mkt in ('ml','spread'):
            if _mkt=='spread':
                st_=((sel_books(pre_sp.get((p['game']['away'],p['game']['home'])), p.get('game')) or {}).get('books') or {}).get('state_templates',{}) if p.get('game') else {}
                e=(st_.get('betmgm' if name=='BetMGM' else 'betrivers') or {}).get(_SIDE) or {}
                if not _sp_line_ok(e): e={}
                if e.get('link'): link=e['link']
                if e.get('price') is not None: ml=e['price']
            else:
                stt=((sel_books(pre.get((p['game']['away'],p['game']['home'])), p.get('game')) or {}).get('state_templates',{})) if p.get('game') else {}
                e=stt.get('betmgm' if name=='BetMGM' else 'betrivers') or {}
                if name=='BetMGM':
                    if e.get(f"{_SIDE}_link"): link=e[f"{_SIDE}_link"]
                    if e.get(f"{_SIDE}_ml") is not None: ml=e.get(f"{_SIDE}_ml")
                if name=='BetRivers':
                    # owner 9/29 standing order: chips lead into the exact market for the pick - the
                    # side-specific coupon link (event + selection into the betslip) beats the bare
                    # event page. Placeholders resolve at build: pickType=single, wager left empty
                    # (verified on il.betrivers.com 9:51 PT: coupon=single|<outcomeId>| opens the
                    # event with the exact selection in the slip, wager blank for the user).
                    _brl=e.get(f"{_SIDE}_link") or e.get('event')
                    if _brl: link=_brl.replace('{pickType}','single').replace('{wagerAmount}','')
                    if e.get(f"{_SIDE}_ml") is not None: ml=e.get(f"{_SIDE}_ml")
        if name=='Kalshi' and p.get('kalshi'):
            link=p['kalshi']['url']
            tick=p['kalshi']['url'].rstrip('/').split('/')[-1].upper()
            _kx=_kal_explicit(p.get('kalshi'))
            _kpk=_kal_pin_key(p,_kx)  # this chip's Kalshi pin slot (== _sk for a pick without a side)
            if _kx:
                # explicit market + side: that market's own side ask, never a team match (the ship
                # ceiling below compares the same side's ask)
                _kwhat=f'market {_kx[0]} side {_kx[1]}'
                _sfx,_kc=kal_market_side(*_kx)
            else:
                _kside=(p.get('kalshi') or {}).get('team','')
                _kwhat=f'team {_kside!r}'
                _sfx,_kc=kal_market(tick,_kside)
            _gate=(p.get('kalshi') or {}).get('gate_cents')
            if _gate is not None and _kc is not None and _kc>_gate:
                # ship condition (main, Sep 26 7:17 AM): pick ships only at gate_cents-or-better executable ask.
                # Display-only rebuilds (no pick-content change) skip it - the card shipped at its condition already.
                if _DISPLAY_ONLY:
                    print(f"DISPLAY-ONLY: {p.get('name')} Kalshi ask {_kc}c above ship ceiling {_gate}c - condition skipped, pick content unchanged", file=sys.stderr)
                elif p.get('result') or p.get('_final'):
                    # settled pick: the ship condition was evaluated at entry - a post-final 100c ask is
                    # settlement, not a price. Settled markets keep their entry price (J-099); never gate on it.
                    print(f"SETTLED: {p.get('name')} graded - Kalshi ship ceiling skipped (entry condition already met)", file=sys.stderr)
                elif os.environ.get('RP_REFRESH')=='1':
                    # refresh quarantine (Sep 29 21:04Z Leafs incident; option (a), main 2:43 PM PT): the ceiling
                    # is an ENTRY gate, evaluated at publish. A refresh-class rebuild never re-gates a shipped
                    # pick - the tripped market is quarantined (chip keeps the locked card price via LOCKED BAKE
                    # below) and the rest of the build ships. Publish/candidate builds keep the hard fail.
                    print(f"REFRESH QUARANTINE: {p.get('name')} Kalshi ask {_kc}c above ship ceiling {_gate}c - refresh keeps locked card price, build continues (entry condition evaluated at publish)", file=sys.stderr)
                elif _uw:
                    # in play (root fix, Sep 26 record-ship block): the ship condition was evaluated at entry;
                    # a live in-play ask is not an entry price. Per-leg freeze-at-kickoff doctrine: the chip
                    # uses the pinned pre-game snapshot below; the ceiling must never kill an in-play build.
                    print(f"IN-PLAY: {p.get('name')} Kalshi ask {_kc}c above ship ceiling {_gate}c - ceiling skipped (game underway; chip renders frozen pre-game snapshot)", file=sys.stderr)
                else:
                    print(f"BUILD FAILED: {p.get('name')} Kalshi ask {_kc}c exceeds ship-condition ceiling {_gate}c", file=sys.stderr)
                    sys.exit(3)
            # bound when it shipped (display-only: the published card) or settled: no side or market checks
            _kal_skip=_DISPLAY_ONLY or p.get('result') or p.get('_final')
            if _kx and not _kal_skip:
                # a late post of a new pick: an approved publish (RP_PUBLISH=1) after the start of a pick whose Kalshi pin
                # is not in the ledger (a pick an earlier approved publish shipped has one, written at that publish)
                _klate=bool(_uw and os.environ.get('RP_PUBLISH')=='1' and not ((SHIPPED.get(_kpk) or {}).get('Kalshi') or {}).get('cents'))
                try:
                    if _kc is not None and not (os.environ.get('RP_REFRESH')=='1' or _uw):
                        _kal_publish_check(p,_kx,_kc)  # pre-game publish: the side and the market binding, and the lock checks
                    elif _sfx:
                        # a refresh build, an in-play rebuild or a late post (RP_PUBLISH=1 after the start) of a card that is
                        # not the published one: the side and market binding read only the market's text, so they still run
                        # (Oct 6 second review); the lock checks do not (an in-play ask is no entry price, a refresh never
                        # re-gates)
                        _kal_publish_check(p,_kx,_kc,price=False)
                    else:
                        # a market that no longer resolves has no text to read, but its ticker still names its class, day
                        # and game (third review, Oct 6): bound before the unresolved path below prices it from its pin
                        _kal_bind_event(p,_kx)
                        if _klate:
                            print(f"BUILD FAILED: {p.get('name')} - {_kx[0]} does not resolve on a publish after the start (RP_PUBLISH=1, game under way) and the ledger holds no Kalshi pin of this pick: a new pick's market is bound before it ships, never priced from its lock unbound", file=sys.stderr)
                            sys.exit(3)
                except _KalUnread as _ke:
                    # a binding this build could not read: a publish (pre-game, or a late post of a new pick) and a
                    # pre-game refresh hold as on any failed binding; an in-play rebuild prices it as a market that no
                    # longer resolves there (the pinned pre-game snapshot below), never a live ask
                    if _klate or not _uw:
                        print(f"BUILD FAILED: {_ke}", file=sys.stderr)
                        sys.exit(3)
                    print(f"KALSHI BINDING UNREAD: {_ke} - in play: priced as an unresolved market, from the pinned pre-game snapshot (a binding read and wrong still fails)", file=sys.stderr)
                    _sfx=''
            if _uw:
                # in play (never-blank + phase provenance, Sep 26): freeze the last PRE-GAME snapshot -
                # SHIPPED carryover first, manifest ship cents as fallback; never a live in-play ask
                # (an in-play 99c beside pre-game closers poisons every same-phase comparison).
                _frozen=((SHIPPED.get(_kpk) or {}).get('Kalshi') or {}).get('cents') or (p.get('kalshi') or {}).get('cents')
                if _frozen and _frozen!=_kc:
                    print(f"IN-PLAY FREEZE: {p.get('name')} Kalshi live ask {_kc} - frozen to pre-game snapshot {_frozen}c", file=sys.stderr)
                    _kc=_frozen
                if _frozen:
                    # kickoff lock (tester caveat, build 1790470472): persist the pin so the snapshot
                    # survives in the ledger - the original publish predates the ledger's PM-arm lines.
                    NEWSHIPPED.setdefault(_kpk,{})['Kalshi']={'link':link,'cents':_frozen,'commence':_cm}
            else:
                NEWSHIPPED.setdefault(_kpk,{})['Kalshi']={'link':link,'cents':_kc,'commence':_cm}
            if not _sfx or _kc is None:
                # e4f128e absorbed (run 36262260747): Kalshi delists/halts in-play markets - an
                # unresolved market must not kill underway/display-only rebuilds. Degrade to the
                # pinned snapshot (SHIPPED ledger first, manifest ship cents as fallback). Pre-game
                # NEW content still hard-fails (ship condition must re-verify a real market).
                _pin=((SHIPPED.get(_kpk) or {}).get('Kalshi') or {}).get('cents') or (p.get('kalshi') or {}).get('cents')
                if (_DISPLAY_ONLY or _uw) and _pin is not None:
                    print(f"IN-PLAY DEGRADE: {p.get('name')} Kalshi market unresolved under {tick} - pinned snapshot {_pin}c (market closed/halted in-play)", file=sys.stderr)
                    _urf("EXECUTE","C=3 F=3 R=1 U=1 V=2 CE=1 T=high","in-play degrade to pinned snapshot",f"{p.get('name')} under {tick}: Kalshi delisted/halted in-play, pinned {_pin}c is the last verified pre-game quote; a stale-labeled-honest chip beats a killed build")
                    _kc=_pin
                elif _uw:
                    # regression gate Sep 26 (11:21 AM incident, 3h outage): an in-play delisting with NO
                    # pinned snapshot must not kill the build either - degrade to an honest unpriced chip
                    # (st:'unknown', no cents). Pre-game NEW content still hard-fails below.
                    print(f"IN-PLAY DEGRADE: {p.get('name')} Kalshi market unresolved under {tick} and no pinned snapshot - chip ships unpriced (honest unknown), build continues", file=sys.stderr)
                    _urf("EXECUTE","C=3 F=3 R=1 U=2 V=2 CE=1 T=high","in-play degrade to honest unpriced",f"{p.get('name')} under {tick}: no pinned snapshot exists; UNKNOWN is not a failure (outcome_truth three-way verdict) - ship st:unknown, never invent a price")
                    _kc=None
                else:
                    # Sep 26 hunter ruling: a stale price posing as fresh is worse than no build.
                    print(f"BUILD FAILED: Kalshi market unresolved for {p.get('name')} {_kwhat} under {tick}", file=sys.stderr)
                    _urf("ABORT","C=3 F=0 R=3 U=2 V=3 CE=0 T=high","pre-game NEW content hard-fail",f"{p.get('name')} under {tick}: no live market, no pin, not underway - shipping would pose an unverified price as fresh (hunter ruling Sep 26)")
                    sys.exit(3)
            # LOCKED-PRICE BAKE (Sep 27 7:47 tester NO-GO, main directive): the picked chip always
            # bakes the LOCKED card price (manifest kalshi.cents, "Kalshi ask at lock"), never the
            # live ask pulled at build time. Live ask still feeds the ship-condition ceiling above;
            # the baked snapshot is the lock. Client-side ticking still refreshes the page live.
            _lck=(p.get('kalshi') or {}).get('cents')
            if _lck is not None and _kc is not None and _kc!=_lck:
                print(f"LOCKED BAKE: {p.get('name')} chip pinned to locked {_lck}c (live ask {_kc}c at build)", file=sys.stderr)
                _kc=_lck
            label=(f"KAL {c2ml(_kc)}" if _kc else "KAL")+inst  # user Sep 26 12:58 PM: ALL chips American, PM arms included (supersedes U-DISP-001 c1)  # in play _kc is the frozen last-known price - never blank (inspector Sep 26)
            best=(p.get('best_book')=='Kalshi')
            _kside_html=html.escape(_sfx)  # Kalshi-scoped: never rebind the pick side
            _pr.append((len(out), c2ml_int(_kc) if _kc else None))
            _kcattr=f' data-cents="{_kc}"' if _kc else ''
            _kcattr+=_mkrec('Kalshi',*(_kal_rec(_kx) if _kx else (tick,tick+'-'+_kside_html,_kside_html)),cents=_kc,link=link,ph=_ph,ts=(((SHIPPED.get(_kpk) or {}).get('Kalshi') or {}).get('ts') or '') if _uw else '',st=('ok' if _kc else 'unknown'))
            out.append(f'<a class="chip%%BEST%%"{bkstyle(short)} href="{html.escape(link)}" data-book="KAL"{_kal_tick_attrs(_kx,tick,_kside_html)}{_dm}{_kcattr} target="_blank" rel="noreferrer">%%STAR%%{bkimg(short)}{label}</a>')
            continue
        if name=='Polymarket':
            if not p.get('polymarket'): continue
            slug=poly_event_slug(p['polymarket']['url']) or ''
            _us=(p.get('polymarket_us') or {}).get('url') or ''
            if _us and slug and poly_event_slug(_us)!=slug:
                # Sep 26 relocation-alias trap (hou-ath vs hou-oak): the .com slug is the
                # gamma-verifiable source of truth; a disagreeing .us slug is never bound.
                print(f"POLY SLUG WARNING: {p.get('name')} .us slug {poly_event_slug(_us)} != verified {slug} - using verified", file=sys.stderr)
            web=_poly_us_url(slug) if slug else (_us or ''); app=web
            sub=poly_sub(p['polymarket']['url']) or ''
            # price basis: gamma outcomePrices = mid/last, NOT the ask (auditor-confirmed Sep 26);
            # .us search snapshots are stale/unreliable - gamma is the build-time source of truth.
            if _uw:
                # in play: freeze the verified PRE-GAME snapshot (SHIPPED carryover, then manifest
                # polycents) - never a live in-play gamma quote in the frozen comparison set.
                cents=((SHIPPED.get(_sk) or {}).get('Polymarket') or {}).get('cents') or p.get('polycents')
                if cents and _POLY_US_PRICED: NEWSHIPPED.setdefault(_sk,{})['Polymarket']={'link':web,'cents':cents,'commence':_cm}
            else:
                cents=poly_price(p['polymarket']['url'],kw) or p.get('polycents')
                if cents and _POLY_US_PRICED: NEWSHIPPED.setdefault(_sk,{})['Polymarket']={'link':web,'cents':cents,'commence':_cm}
            if not _POLY_US_PRICED: cents=None  # P1: no .com-gamma price on a .us link
            _usv=(p.get('polymarket_us') or {})
            if _usv.get('verified'):
                if _usv.get('url'): web=_usv['url']; app=web  # 9/27 8:34 feed: hub-verified .us URL verbatim
                if _usv.get('cents'):
                    cents=_usv['cents']  # .us pick-side mid - the ONLY price a .us chip may wear
                    NEWSHIPPED.setdefault(_sk,{})['Polymarket']={'link':web,'cents':cents,'commence':_cm}
            # never-blank (inspector Sep 26): entry odds are the last-resort fallback on the
            # picked book. Never a bare 'POLY' when any price was ever known.
            _pcattr=f' data-cents="{round(cents)}"' if cents else ''
            _pcattr+=_mkrec('Polymarket',slug,sub or slug,_SIDE,cents=cents,link=web,ph=_ph,ts=(((SHIPPED.get(_sk) or {}).get('Polymarket') or {}).get('ts') or '') if _uw else '',st=('ok' if cents else 'unknown'))
            label=(('POLY '+str(c2ml(cents))) if cents else 'POLY')+inst  # priced only from verified .us cents (never .com)
            best=(p.get('best_book')=='Polymarket') and bool(cents)  # an unpriced POLY row never takes the star
            _pr.append((len(out), (c2ml_int(cents) if cents else None)))
            _polyattrs=(f' data-polyslug="{html.escape(slug)}" data-polysub="{html.escape(sub)}" data-polykw="{html.escape(kw)}"') if _POLY_US_PRICED else ''  # P1: no slug attrs -> client tick cannot re-price from .com gamma
            out.append(f'<a class="chip%%BEST%%"{bkstyle("POLY")} href="{html.escape(web)}" data-book="POLY" data-sb="{html.escape(web)}" data-app="{html.escape(app)}"{_dm}{_polyattrs}{_pcattr} onclick="return rpRoute(event,this)" target="_blank" rel="noreferrer">%%STAR%%{bkimg("POLY")}{label}</a>')
            continue
        if link and p.get('game'):
            _sk=_ship_key(p)
            NEWSHIPPED.setdefault(_sk,{})[name]={'link':link,'ml':ml,'commence':p['game'].get('commence','')}
        if not link and p.get('game'):
            _se=SHIPPED.get(_ship_key(p),{}).get(name)
            if _se and _stale_carryover(name,_se.get('link'),p.get('game')): _se=None
            if _se: link=_se.get('link'); ml=_se.get('ml')
        if not link and ml is not None:
            # Sep 29 line-shop seam: prices-only book data (no deep link) renders as an inert PRICED chip -
            # never a fake href, never a dropped book. Same honesty pattern as the in-play freeze.
            _lbl=(f"{short} {ml:+d}")+inst
            _pr.append((len(out), ml))
            _mr=_mkrec(name,_eid,_mkt,_SIDE,ml=ml,link='',ph=_ph,lv='none',st='ok')
            out.append(f'<span class="chip%%BEST%% rpnontap"{bkstyle(short)} data-book="{short}"{_dm}{_mr}>{bkimg(short)}{html.escape(_lbl)}</span>')
            continue
        if not link:
            if _uw:
                # in-play (inspector Sep 26): books pull markets at commence; freeze the last-known
                # price when we have one, else unpriced - the chip never drops, never goes blank.
                _lbl=(f"{short} {ml:+d}" if ml is not None else short+' \u2014')+inst  # watchdog Sep 26: explicit unpriced state - never a bare chip that reads broken
                _pr.append((len(out), ml))
                _mr=_mkrec(name,_eid,_mkt,_SIDE,ml=ml,link='',ph=_ph,lv='none',st=('ok' if ml is not None else 'unknown'))
                _upcls='' if ml is not None else ' rpunpriced'
                out.append(f'<span class="chip%%BEST%% rpnontap{_upcls}"{bkstyle(short)} data-book="{short}"{_dm}{_mr}>{bkimg(short)}{html.escape(_lbl)}</span>')
            continue  # no game-level link -> drop chip (pre-game only)
        best=(p.get('best_book')==name)
        # in-play (inspector ruling Sep 26): freeze each book's last-known price - ml from the live
        # feed or the SHIPPED carryover above; the chip never goes blank and the link still carries
        # to the live market. No price ever known -> unpriced inert chip, never a dropped chip.
        label=(f"{short} {ml:+d}" if ml is not None else short+' \u2014')+inst  # watchdog Sep 26: explicit unpriced state at core - every book, every surface
        # star renders left of logo at append time
        if name in ('FanDuel','DraftKings'):
            # exact PM market url or fail-closed (complaint-lens via main 9/26): a generic Predicts/Predictions
            # homepage never substantiates a displayed selection, on any surface.
            pm=((p.get('fdp') or {}).get('url')) if name=='FanDuel' else ((p.get('dkp') or {}).get('url'))
            pmapp=('https://predicts.fanduel.com/' if pm else '') if name=='FanDuel' else ''
            nopm='' if pm else ' data-nopm="1"'
            _pmattr=(' data-pm="'+html.escape(pm)+'"') if pm else ''
            _tm='{state}' in link
            _tmattr=' data-template="1"' if _tm else ''
            _href='https://www.'+BKDOM[short] if _tm else link
            _pr.append((len(out), ml))
            _mr=_mkrec(name,_eid,_mkt,_SIDE,ml=ml,link=link,ph=_ph,st=('ok' if ml is not None else 'unknown'))
            out.append(f'<a class="chip%%BEST%%"{bkstyle(short)} href="{html.escape(_href)}" data-book="{short}"{_dm}{_mr} data-sb="{html.escape(link)}"{_pmattr} data-pmapp="{html.escape(pmapp)}"{nopm}{_tmattr} onclick="return rpRoute(event,this)" target="_blank" rel="noreferrer">%%STAR%%{bkimg(short)}{html.escape(label)}</a>')
        elif '{state}' in link:
            # Sep 26 inspector ruling (J-112 class extended to singles): a priced chip on a generic
            # destination violates game-level-or-no-chip. Static HTML ships a priced NON-TAPPABLE span
            # carrying the template in data-sbt; rpTapify (in rpFilter) swaps it to a deep-link anchor
            # once the reader's state is known and the book is live there, so the tap always lands on the exact game at their book.
            _pr.append((len(out), ml))
            _mr=_mkrec(name,_eid,_mkt,_SIDE,ml=ml,link=link,ph=_ph,st=('pending' if ml is not None else 'unknown'))  # audit finding 5: pending (state-unverified) prices never take the best-line star or set the range - _finalize_chip_rows admits st=='ok' only
            out.append(f'<span class="chip%%BEST%% rpnontap rppending"{bkstyle(short)} data-book="{short}"{_dm}{_mr} data-sbt="{html.escape(link)}" data-template="1">%%STAR%%{bkimg(short)}{html.escape(label)}</span>')
        else:
            _pr.append((len(out), ml))
            _mr=_mkrec(name,_eid,_mkt,_SIDE,ml=ml,link=link,ph=_ph,st=('ok' if ml is not None else 'unknown'))  # tester gate 9/26: EVERY priced chip carries a record
            out.append(f'<a class="chip%%BEST%%"{bkstyle(short)} href="{html.escape(link)}" data-book="{short}"{_dm}{_mr} data-sb="{html.escape(link)}" onclick="return rpRoute(event,this)" target="_blank" rel="noreferrer">%%STAR%%{bkimg(short)}{html.escape(label)}</a>')
    # U-GEO-002 platform-arm chips (PS6: arms are distinct platforms) - DK Predictions / FD Predicts.
    # Priced only from a verified market record (fail closed); otherwise an unpriced platform chip
    # on a verified destination (predictions.draftkings.com / fanduel.com/predicts - verified Sep 26).
    for _arm,_albl,_aurl,_pmkey in (('DKP','DK Predictions','https://predictions.draftkings.com/','dkp'),('FDP','FD Predicts','https://www.fanduel.com/predicts','fdp')):
        if _arm=='FDP': continue  # his call Sep 26 4:00 PM: FD Predicts chip hidden on ALL cards until the state-gated FD pipeline ships - restored by the queued DK+FD pipeline work
        _pm=(p.get(_pmkey) or {})
        _pmu=_pm.get('url');_pmc=_pm.get('team_cents') if _pm.get('team_cents') is not None else _pm.get('cents')  # d03ba56 contract: team_cents is the pick-side price (harvest snapshot); 'cents' = legacy key
        if _pmu and _pmc is not None:
            _pr.append((len(out),c2ml_int(_pmc)))
            _mr=_mkrec(_arm,_eid,_mkt,_SIDE,ml=None,cents=_pmc,link=_pmu,ph=_ph,st=('ok' if _pmc is not None else 'unknown'))
            out.append(f'<a class="chip%%BEST%%"{bkstyle(_arm)} href="{html.escape(_pmu)}" data-book="{_arm}"{_dm}{_mr} data-sb="{html.escape(_pmu)}" data-cents="{_pmc}" onclick="return rpRoute(event,this)" target="_blank" rel="noreferrer">{bkimg(_arm)}{html.escape(_albl+" "+c2ml(_pmc))}</a>')  # parity fix Sep 26: priced prediction-arm chips carry market identity like every other priced chip - the line-shop guard was silently excluding them (MSST card lost its range line in KAL+DKP-only states)
        # unpriced prediction-arm chips are never emitted: a chip requires a verified priced record (url + cents), fail closed
    # build-time star = same max-American rule as client rpBestStar: the star never sits on
    # anything but the best displayed price, and never in play.
    _win=None
    _cand=[(i,v) for i,v in _pr if v is not None and i<len(out)]
    if _cand: _win=max(_cand,key=lambda t:t[1])[0]  # star marks the best DISPLAYED price - frozen prices in play included (inspector Sep 26)
    out=[o.replace('%%BEST%%',' best' if i==_win else '').replace('%%STAR%%',star if i==_win else '') for i,o in enumerate(out)]
    # J-110 (Sep 26): settled-link retirement + tap pass. Feed-verified settled + retired
    # destination -> chip freezes non-tappable with brand fill + entry price. Dead link on a
    # live/upcoming event -> chip dropped until a working exact-market link exists.
    _kept=[]
    for _o in out:
        # destinations a tap can actually reach: data-pm (FD/DK outside sportsbook states),
        # then data-sb/href. {state} templates resolve client-side - skipped here.
        _pm=re.search(r'data-pm="([^"]+)"',_o)
        _nopm=' data-nopm="1"' in _o
        _cands=[]
        if _pm and not _nopm: _cands.append(html.unescape(_pm.group(1)))
        for _m in (re.search(r'data-sb="([^"]+)"',_o),re.search(r'href="([^"]+)"',_o)):
            if _m:
                _u2=html.unescape(_m.group(1))
                if '{state}' not in _u2 and _u2 not in _cands: _cands.append(_u2)
        _dead=[u for u in _cands if not _link_alive(u)]
        if not _dead:
            _kept.append(_o); continue
        if p.get('_final'):
            # settled + retired destination: freeze the chip non-tappable, brand fill + entry price stay
            _o=re.sub(r'<a class="chip','<span class="chip',_o)
            _o=re.sub(r' href="[^"]*"','',_o)
            _o=re.sub(r' onclick="[^"]*"','',_o)
            _o=re.sub(r' target="_blank" rel="noreferrer"','',_o)
            # frozen chips must leave every live-tick selection set (sentinel, Sep 26)
            _o=re.sub(r' data-(kalticker|kalside|kalpx|polyslug|polysub|polykw|pm|pmapp|sb|app|book)="[^"]*"','',_o)
            _o=_o.replace('</a>','</span>')
            print(f"LINK FROZEN: {p.get('name')} settled chip, retired destination: {_dead[0]}", file=sys.stderr)
        else:
            if _pm and html.unescape(_pm.group(1)) in _dead and len(_dead)<len(_cands):
                # live/upcoming with a surviving sb destination: retire only the dead pm path
                print(f"LINK RETIRE: {p.get('name')} dead predictions link, sb link kept: {_dead[0]}", file=sys.stderr)
                _o=re.sub(r' data-pm="[^"]*"','',_o)
                _o=re.sub(r' data-pmapp="[^"]*"','',_o)
                _o=_o.replace('<a class="chip','<a data-nopm="1" class="chip',1)
            else:
                print(f"LINK DROP: {p.get('name')} dead link on live/upcoming event: {_dead[0]}", file=sys.stderr)
                continue
        _kept.append(_o)
    return _finalize_chip_rows(_kept, _COLL[0])


def lineshop_html(prs, underway=False):
    prs=[v for v in prs if v is not None]
    if len(prs)<2: return ''
    def ip(a): return 100.0/(a+100) if a>0 else (-a)/((-a)+100.0)
    best=max(prs); worst=min(prs)
    edge=(ip(worst)-ip(best))*100
    if edge<0.05: return ''
    if underway:  # frozen pre-game closers: historical reference, never obtainable-now language (swamp 9/26)
        return '<div class="rplineshop" style="font-size:11px;color:#8a8f98;margin:3px 0 0">pre-game range: %+d to %+d</div>'%(worst,best)
    return '<div class="rplineshop" style="font-size:11px;color:#8a8f98;margin:3px 0 0">line shop: %+d to %+d &middot; %.1f%% edge at the best price</div>'%(worst,best,edge)
_chips_fn=chips
# Chronological pick order within each league (user, Sep 25 4:48 PM); league groups keep first-appearance order. Finished-first reorder stays client-side (rpFinalsTop).
_lg_seen={}
for _p in man['picks']:
    _lgk=_p.get('espn_league','')
    if _lgk not in _lg_seen: _lg_seen[_lgk]=len(_lg_seen)
man['picks'].sort(key=lambda _p:(_lg_seen.get(_p.get('espn_league',''),99), (_p.get('game') or {}).get('commence','') or '9999'))
for _i,_p in enumerate(man['picks'],1): _p['num']=_i  # card display order IS the pick number (matches game-N.html + GAME header)

# Class fix (9/25 Astros home-row lapse): bind every MLB row to its immutable gamePk, resolved
# ONCE server-side, so the client never depends on a fragile date+name schedule lookup.
GPK={}
try:
    import urllib.request as _u2
    from zoneinfo import ZoneInfo as _ZI
    import datetime as _dt2
    _dates=set()
    for _p2 in man['picks']:
        if (_p2.get('espn_league') or '')!='baseball/mlb': continue
        _c=((_p2.get('game') or {}).get('commence','') or '')
        try: _dates.add(_dt2.datetime.fromisoformat(_c.replace('Z','+00:00')).astimezone(_ZI('America/Los_Angeles')).date().isoformat())
        except Exception: pass
    for _ds in sorted(_dates):
        try:
            _req=_u2.Request('https://statsapi.mlb.com/api/v1/schedule?sportId=1&date='+_ds+'&hydrate=team',headers={'User-Agent':'python-urllib/3.10'})
            _dd=json.load(_u2.urlopen(_req,timeout=12))
            for _x in _dd.get('dates',[]):
                for _gm in _x.get('games',[]):
                    _t=_gm.get('teams',{})
                    GPK.setdefault((_t['away']['team']['name'],_t['home']['team']['name']),[]).append((str(_gm['gamePk']),_t['away']['team'].get('abbreviation',''),_t['home']['team'].get('abbreviation',''),_gm.get('gameDate','')))
        except Exception: pass
except Exception: pass
# doubleheader-safe: disambiguate same-matchup games by closest start time to the card's commence
def _gpk_for(away,home,commence=''):
    cands=GPK.get((away,home)) or []
    if len(cands)<2: return (cands[0][:3] if cands else ('','',''))
    try:
        _ct=_dt2.datetime.fromisoformat((commence or '').replace('Z','+00:00'))
        def _dist(c):
            try: return abs((_dt2.datetime.fromisoformat(c[3].replace('Z','+00:00'))-_ct).total_seconds())
            except Exception: return 9e9
        return min(cands,key=_dist)[:3]
    except Exception: return cands[0][:3]
def _eid_resolve(man):
    # Sep 26 builder fix: every pick should carry its ESPN event id - MLB binds by gpk, other leagues
    # have no gpk, and an empty eid leaves the 60s odds tick on token+date fallback (J-108 class).
    cache={}
    try:
        _reg=json.load(open(os.path.join(os.path.dirname(__file__),'..','config_leagues.json')))['leagues']
    except Exception: _reg={}
    prms={}
    for v in _reg.values():
        if v.get('espn'): prms[v['espn']]=('&'+v['espn_params']) if v.get('espn_params') else ''
    for p in man.get('picks',[]):
        g=p.get('game') or {}
        if not p.get('espn_league') or not g.get('away') or not g.get('home'): continue
        lg=p['espn_league']; d=_pt_date(g.get('commence',''))
        if not d: continue
        key=(lg,d)
        if key not in cache:
            try:
                cache[key]=_espn_get('https://site.api.espn.com/apis/site/v2/sports/%s/scoreboard?dates=%s%s'%(lg,d.replace('-',''),prms.get(lg,''))).get('events',[])
            except Exception: cache[key]=[]
        at=g['away'].lower(); ht=g['home'].lower()
        best=None; bestd=9e18
        for ev in cache[key]:
            comps=[]
            if ev.get('competitions'): comps.append(ev['competitions'][0])
            for gr in ev.get('groupings',[]): comps.extend(gr.get('competitions') or [])
            for c in comps:
                nm={((x.get('team') or {}).get('displayName','').lower()):x.get('homeAway') for x in c.get('competitors',[])}
                am=[n for n in nm if at in n or n in at]; hm=[n for n in nm if ht in n or n in ht]
                if not am or not hm: continue
                if nm[am[0]]!='away' or nm[hm[0]]!='home': continue
                try:
                    d0=_dt2.datetime.fromisoformat((g.get('commence','') or '').replace('Z','+00:00'))
                    d1=_dt2.datetime.fromisoformat((ev.get('date','') or '').replace('Z','+00:00'))
                    if d0.tzinfo is None: d0=d0.replace(tzinfo=_dt2.timezone.utc)
                    if d1.tzinfo is None: d1=d1.replace(tzinfo=_dt2.timezone.utc)
                    dd=abs((d1-d0).total_seconds())
                except Exception: dd=None  # sentinel Sep 26: a failed compare must NEVER win the argmin
                if dd is None: continue
                if dd<bestd: best=ev; bestd=dd
        if best is not None and best.get('id') and bestd<=30*3600:
            if g.get('eid') and str(g['eid'])!=str(best['id']):
                # Sep 26: never trust a manifest eid the feed contradicts - teams+date win
                print(f"EID OVERRIDE: {p.get('name')} manifest eid {g['eid']} -> feed {best['id']}", file=sys.stderr)
            g['eid']=str(best['id'])
            comps=[]
            if best.get('competitions'): comps.append(best['competitions'][0])
            for gr in best.get('groupings',[]): comps.extend(gr.get('competitions') or [])
            for c in comps:
                _st=(c.get('status') or {}).get('type') or {}
                if _st.get('completed') or _st.get('state')=='post': p['_final']=True
        elif g.get('eid'):
            # sentinel Sep 26: an unverifiable eid is suppressed, never shipped on team-name faith -
            # the ESPN tick/link dies with it rather than pointing at an arbitrary same-team event
            print(f"EID SUPPRESSED: {p.get('name')} manifest eid {g['eid']} failed feed verification (best delta {bestd if best is not None else 'n/a'}) - tick/link suppressed", file=sys.stderr)
            g['eid']=''
        if best is None and not g.get('eid') and lg.startswith('mma/'):
            # multi-fight cards (DWCS/UFC): the fight is a COMPETITION nested in the card event,
            # never a top-level event, and summary 404s on fight ids. Bind ceid (card) + comp
            # (fight); eid STAYS EMPTY so every event-level lane keeps its fail-closed behavior.
            for ev in cache[key]:
                for c in (ev.get('competitions') or []):
                    nm=[((x.get('athlete') or {}).get('displayName','').lower()) for x in c.get('competitors',[])]
                    am=[n for n in nm if n and (at in n or n in at)]; hm=[n for n in nm if n and (ht in n or n in ht)]
                    if not am or not hm or am[0]==hm[0]: continue
                    g['ceid']=str(ev.get('id') or ''); g['comp']=str(c.get('id') or '')
                    _st=(c.get('status') or {}).get('type') or {}
                    if _st.get('completed') or _st.get('state')=='post': p['_final']=True
                    print(f"COMP BIND: {p.get('name')} -> card {g['ceid']} fight {g['comp']}", file=sys.stderr)
                    break
                if g.get('comp'): break
_eid_resolve(man)
rows=[]
_row_lgs=[]
last_lg=None
SEEN=[]
for p in man['picks']:
    lg=p.get('espn_league','')
    if lg!=last_lg:
        lbl=LG_LABEL.get(lg) or (lg.split('/')[-1].replace('-',' ').title() if lg else 'Other')
        ball=LG_BALL.get(lg,'\U0001f3c5')
        if lg or not _V2:  # A league-less pick has no invented 'Other' league heading.
            rows.append(f'<div class="lghead"><span style="display:inline-flex;align-items:center;justify-content:center;width:26px;height:26px;margin-right:8px;font-size:17px">{ball}</span>{html.escape(lbl)}</div>')
            _row_lgs.append(lg)
        last_lg=lg
    ch=chips(p)
    for _mm in re.finditer(r'<a [^>]*data-book="([A-Z]+)"[^>]*>', ch):
        # Sep 26: guard the EFFECTIVE destination - templated chips carry a generic href and the
        # real {state} template in data-sb; comparing hrefs false-alarms on the shared base domain.
        _tag=_mm.group(0)
        if 'data-platform="1"' in _tag: continue  # platform-level arm destinations (DK Predictions/FD Predicts) are not game-scoped - the doubleheader guard protects market links only
        _m2=re.search(r'data-sb="([^"]+)"',_tag) or re.search(r'href="([^"]+)"',_tag)
        if not _m2: continue
        _pg=p.get('game') or {}
        SEEN.append((_mm.group(1), html.unescape(_m2.group(1)), (_pg.get('away',''),_pg.get('home',''),_pg.get('commence',''))))
    chips_html=f'<div class="chips">{ch}</div>' if ch else ''
    ls_html='<div class="rplineshop" style="display:none;font-size:11px;color:#8a8f98;margin:3px 0 0"></div>' if ch else ''  # parity sentinel Sep 26: no baked all-books range - client computes over the visible set only, same as game pages
    espn=html.escape(p.get('espn_league',''))
    mkt=_pick_mclass(p)
    _lnv=_pick_line(p)
    _lnattr=(' data-line="%g"'%_lnv) if (_lnv is not None and mkt in ('spread','total')) else ''  # graded verdict input (rpLsRender)
    g=p.get('game') or {}
    _gk3=_gpk_for(g.get('away',''),g.get('home',''),g.get('commence',''))
    if g.get('gpk'): _gk3=(str(g['gpk']),_gk3[1],_gk3[2])
    _eid=str(g.get('eid') or '')
    if not _eid and p.get('espn_league','')=='mma/ufc' and g.get('ceid'): _eid=str(g['ceid'])  # K19 (9/30 QA, Abushaar class): MMA card data can lack eid - bind the card event (ceid) so the row can resolve; comp below pins the exact fight
    _lga=p.get('espn_league','')
    _ma=_meta_for(_lga,g.get('away','')); _mh=_meta_for(_lga,g.get('home',''))
    def _avimg(mm,overlap=False):
        u=mm.get('logo','')
        if not u: return ''
        st='width:26px;height:26px;object-fit:contain'
        if overlap: st+=';margin-left:-8px'
        return '<img src="%s" alt="" style="%s" onerror="this.remove()">'%(html.escape(u),st)
    _av=_avimg(_ma)+_avimg(_mh,True)
    _avhtml='<span style="display:inline-flex;flex-shrink:0;align-items:center;margin-right:6px">'+_av+'</span>' if _av else ''
    rows.append(f'''<div class="pick" data-espn="{espn}" data-eid="{html.escape(_eid)}" data-ceid="{html.escape(str(g.get('ceid') or ''))}" data-comp="{html.escape(str(g.get('comp') or ''))}" data-gpk="{_gk3[0]}" data-aab="{_gk3[1]}" data-hab="{_gk3[2]}" data-room="g{p['num']}-{(_pt_date(g.get('commence','')) or 'card')}" data-commence="{html.escape(g.get('commence',''))}" data-away="{html.escape(g.get('away',''))}" data-home="{html.escape(g.get('home',''))}" data-side="{p.get('side','away')}" data-market="{mkt}"{_lnattr} data-codds="{html.escape(p.get('odds',''))}" data-stake="{html.escape(re.sub(r'[^0-9.]','',p.get('units','')))}"{(' data-counted="1"' if p.get('result') in ('WIN','LOSS','PUSH') else '')}>
  <div class="pick-head"><a class="gamelink" href="game-{p['num']}.html">{_avhtml}<span class="num">{p['num']}.</span><span class="name">{html.escape(p['name'])}</span></a><span class="meta-grp"><a class="rpmetalink" href="game-{p['num']}.html"><span class="uo"><span class="units">{_ladder_words(p)}</span><span class="odds">{html.escape(p['odds'])}</span></span><span class="oddslock">{_stamp_html(p)}</span></a><a class="rpchatlink" href="game-{p['num']}.html#rpChatPanel" aria-label="live chat"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/></svg><span data-cc></span></a></span></div><span class="ls" data-ls></span>
  <div class="rpstart" data-commence="{html.escape(g.get('commence',''))}">{_pt_time(g.get('commence',''))}</div>
  <div class="sub">{html.escape(p['sub'])}</div>
  {chips_html}
  {ls_html}
</div>''')
    _row_lgs.append(lg)

_cnote_folded=False
if not rows:
    # Empty-slate defense (Sep 26 chaos drill / app_spec Data rules): the page NEVER ships silently
    # empty. Degraded card: explicit state + yesterday's grades, locked layout otherwise intact.
    _y=html.escape(str(man.get('yesterday') or ''))
    # owner 2:55 (screenshot): card_note banner + 'No picks today' slate render as redundant,
    # conflicting empty states. With no picks the note folds INTO the slate as its context line
    # and the standalone banner is suppressed on home (futures page keeps its own copy).
    _cn=html.escape(str(man['card_note'])) if man.get('card_note') else ''
    rows.append('<div class="pick rp-empty"><div class="pick-head"><span class="name">No picks today</span></div>'
                + (f'<div class="sub cnote">{_cn}</div>' if _cn else '')
                + '</div>')  # 3:02: Yesterday line moved above the date header (home-yes strip)
    _cnote_folded=bool(_cn)
    _row_lgs.append('')
    print('EMPTY SLATE: degraded card shipped (no picks in manifest)', file=sys.stderr)

_seen={}
for _bk,_lnk,_gk in SEEN:
    _k=(_bk,_lnk)
    if _k in _seen and _seen[_k]!=_gk:
        print(f"DOUBLEHEADER REGRESSION: {_bk} link reused across different game instances: {_lnk[:120]}", file=sys.stderr)
        sys.exit(2)
    _seen[_k]=_gk

parlay_html=''

# futures book (futures.json) - compact home entry + NEW marker + futures page
FUT=[]
try:
    FUT=json.load(open('futures.json'))
    _led={}
    import os as _os
    _lp='/home/sandbox/rps_tmp/kb/ledger/picks.jsonl'
    if _os.path.exists(_lp):
        for _ln in open(_lp):
            try: _d=json.loads(_ln)
            except Exception: continue
            if str(_d.get('id','')).startswith('F-') and _d.get('team'): _led[_d['team']+'|'+_d['market'].lower().replace(' winner',' champion').replace('LXI champion','LXI Champion')]=_d
    for _f in FUT:
        for _k,_v in _led.items():
            if _v['team']==_f['team'] and (_f['market'].lower().startswith(_v['market'].split()[0].lower()) or _v['market'].split()[0].lower() in _f['market'].lower()):
                _f.setdefault('fair',_v.get('fair_price_est',''));_f.setdefault('prob',_v.get('est_prob',''));_f.setdefault('res',_v.get('resolution',''))
                break
except Exception:
    FUT=[]
# root fix (Sep 26 regression): fair/prob/res now ship INLINE in futures.json - read them off the row,
# ledger join above stays as enrichment only. Loud failure when any row still lacks them (never silent-empty again).
for _f in FUT:
    _f.setdefault('fair',_f.get('fair_price_est',''));_f.setdefault('prob',_f.get('est_prob',''));_f.setdefault('res',_f.get('resolution',''))
import sys as _sys
_missing=[_f.get('team','?') for _f in FUT if not _f.get('fair') or not _f.get('prob') or not _f.get('res')]
if _missing:
    print('FUTURES SHEET VALUES MISSING (fair/prob/res) for: '+', '.join(_missing)+' - futures.json must carry fair_price_est/est_prob/resolution inline (bde1792 contract)', file=_sys.stderr)
fut_ids=[f.get('id','') for f in FUT]
fut_entry=''
if FUT:
    fut_entry=('<div class="sect" style="margin-top:22px">Futures</div>'
      '<a href="futures.html?v={build_sha}" style="display:flex;align-items:center;justify-content:space-between;padding:11px 12px;border:1px solid rgba(127,127,127,.22);border-radius:12px;text-decoration:none;color:inherit">'
      '<span style="font-weight:600">Track every futures pick live<span id="rpFutNew" style="display:none;background:#e5484d;color:#fff;border-radius:8px;font-size:10px;padding:1px 6px;margin-left:8px;vertical-align:2px">NEW</span></span>'
      '<span style="color:#8a8f98;font-size:12px">'+str(len([_x for _x in FUT if not _x.get('settlement')]))+' live &rsaquo;</span></a>')
# guest NFL anytime-TD slate (contract slates/schema_v1.json) - home section hydrates from
# slates/nfl_latest.json; empty state until the first slate lands; stale slates (4d+) fall back to empty
nfl_entry=(
r"""<style>@import url("https://fonts.googleapis.com/css2?family=Inter:wght@400;600;800&display=swap");
body.tab-wooder .layout{grid-template-columns:minmax(0,1fr);max-width:1200px;padding:48px 32px 64px}
#st-wooder{font-family:Inter,-apple-system,system-ui,sans-serif;-webkit-font-smoothing:antialiased}
#st-wooder h1,#st-wooder h2,#st-wooder h3,#st-wooder p{text-transform:none;letter-spacing:normal}
#st-wooder{--wi-surface:#101415;--wi-border:#1d2426;--wi-bstrong:#2a3335;--wi-text:#f2f5f4;--wi-muted:#a7b4b1;--wi-accent:#3bebf5;--wi-win:#4ade80;--wi-pending:#f5b94a}
#st-wooder.on{display:flex;flex-direction:column;gap:48px}
#st-wooder>[data-filter="winners"]{order:1}
#st-wooder>[data-filter="live"]{order:2}
#st-wooder>[data-filter="futures"]{order:3}
#st-wooder>[data-filter="record"]{order:4}
#st-wooder>[data-filter="extras"]{order:5}
#st-wooder>.wi-verify{order:6}
#st-wooder .wi-head{display:flex;flex-direction:column;gap:20px;margin:0;font-size:16px;font-weight:400;letter-spacing:normal;text-transform:none;color:var(--wi-text)}
#st-wooder .wi-head-row{display:flex;align-items:flex-end;justify-content:space-between;gap:24px;flex-wrap:wrap}
#st-wooder .wi-title{font-size:44px;font-weight:800;letter-spacing:-.03em;line-height:1.05;margin:0 0 10px;color:var(--wi-text);text-transform:none}
#st-wooder .wi-guest{display:inline-block;background:#0b6e5f;color:#fff;border-radius:8px;font-size:10px;font-weight:700;letter-spacing:.06em;padding:1px 7px;margin-left:8px;vertical-align:middle}
#st-wooder .wi-sub{font-size:16px;color:var(--wi-muted);max-width:620px;line-height:1.5;margin:0;text-transform:none;letter-spacing:normal;font-weight:400}
#st-wooder .wi-link{font-size:14px;font-weight:600;color:var(--wi-accent);text-decoration:none;white-space:nowrap}
#st-wooder .wi-link:hover{color:#9ff6fb}
#st-wooder .wi-chips{display:flex;gap:8px;flex-wrap:wrap}
#st-wooder .wi-chips .chip{font:inherit;font-size:14px;font-weight:600;color:var(--wi-muted);background:transparent;border:1px solid var(--wi-bstrong);border-radius:999px;padding:9px 16px;cursor:pointer}
#st-wooder .wi-chips .chip:hover{color:var(--wi-text);border-color:#3d4a4d}
#st-wooder .wi-chips .chip[aria-selected="true"]{color:#07090a;background:var(--wi-text);border-color:var(--wi-text)}
#st-wooder .wi-chips .chip:focus-visible{outline:2px solid var(--wi-accent);outline-offset:2px}
#st-wooder .wi-section{display:flex;flex-direction:column;gap:16px}
#st-wooder .wi-section[hidden]{display:none}
#st-wooder .wi-h2{font-size:22px;font-weight:800;letter-spacing:-.02em;margin:0;color:var(--wi-text);text-transform:none}
#st-wooder .wi-h2 small{font-size:14px;font-weight:600;color:var(--wi-muted);letter-spacing:0}
#st-wooder .wi-section-head{display:flex;align-items:baseline;justify-content:space-between;gap:16px;flex-wrap:wrap}
#st-wooder .wi-section-head p{font-size:13px;color:var(--wi-muted);margin:0;font-weight:400}
#st-wooder .card{background:var(--wi-surface);border:1px solid var(--wi-border);border-radius:20px}
#st-wooder .card-meta{font-size:13px;font-weight:600;color:var(--wi-muted);margin:0 0 6px}
#st-wooder .muted{color:var(--wi-muted)}
#st-wooder .wi-live{padding:32px;display:flex;flex-direction:column;gap:24px}
#st-wooder .wi-live-top{display:flex;align-items:flex-start;justify-content:space-between;gap:24px;flex-wrap:wrap}
#st-wooder .wi-live h3{font-size:24px;font-weight:800;letter-spacing:-.02em;margin:0}
#st-wooder .wi-progress{display:flex;flex-direction:column;align-items:flex-end;gap:8px;min-width:220px}
#st-wooder .wi-progress p{font-size:15px;font-weight:600;margin:0}
#st-wooder .wi-progress .won-count{color:var(--wi-win)}
#st-wooder .segs{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:4px;width:220px}
#st-wooder .seg{height:6px;border-radius:3px;background:var(--wi-bstrong)}
#st-wooder .seg.won{background:var(--wi-win)}
#st-wooder .wi-legs{border-top:1px solid var(--wi-border);margin:0;padding:0;list-style:none}
#st-wooder .wi-leg{display:grid;grid-template-columns:24px minmax(0,2fr) minmax(0,1.4fr) minmax(0,1.4fr);gap:16px;align-items:center;padding:14px 0;border-bottom:1px solid var(--wi-border)}
#st-wooder .wi-leg .dot{width:10px;height:10px;border-radius:50%;background:var(--wi-bstrong)}
#st-wooder .wi-leg .pick{font-size:16px;font-weight:600}
#st-wooder .wi-leg .wi-mkt{font-weight:400;color:var(--wi-muted);font-size:14px}
#st-wooder .wi-leg .game{font-size:14px;color:var(--wi-muted)}
#st-wooder .wi-leg .result{font-size:14px;font-weight:600;text-align:right}
#st-wooder .wi-leg .result .rptixtrk,#st-wooder .wi-leg .result .rpevtrk{font-size:12px;font-weight:400}
#st-wooder .wi-leg.won .dot{background:var(--wi-win)}
#st-wooder .wi-leg.won .result{color:var(--wi-win)}
#st-wooder .wi-leg.pending .dot{background:var(--wi-pending)}
#st-wooder .wi-leg.pending .result{color:var(--wi-pending)}
#st-wooder .wi-leg.lost .dot{background:#8a8f98}
#st-wooder .wi-leg.lost .result{color:#8a8f98}
#st-wooder .wi-leg .wi-legnote{grid-column:2/-1;font-size:12px;color:var(--wi-muted)}
#st-wooder .wi-badges{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
#st-wooder .wi-badge{border-radius:8px;font-size:11px;font-weight:700;padding:1px 8px}
#st-wooder .wi-badge-on{background:#0b6e5f;color:#fff}
#st-wooder .wi-badge-boost{background:#7c3aed;color:#fff}
#st-wooder .wi-badge-warn{background:rgba(216,162,58,.18);color:#b07708}
#st-wooder .wi-badge-ghost{color:var(--wi-muted);font-size:12px}
#st-wooder .wi-note,#st-wooder .wi-xnote{font-size:12px;color:var(--wi-muted)}
#st-wooder .wi-grid-2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px}
#st-wooder .wi-grid-2.tight{gap: 16px; align-items: start;}
#st-wooder .wi-win-stats{display: flex; gap: 20px; font-size: 12px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; color: var(--wi-muted);}
#st-wooder .wi-win-stats b{color: var(--wi-win); font-variant-numeric: tabular-nums;}
#st-wooder .slip{background: linear-gradient(180deg, #0f1516 0%, #0c1011 100%); border: 1px solid var(--wi-border); border-radius: 14px; overflow: hidden; font-variant-numeric: tabular-nums; position: relative;}
#st-wooder .slip::before{content: ""; position: absolute; inset: 0 auto 0 0; width: 3px; background: var(--wi-win);}
#st-wooder .slip-head{display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 4px 16px; align-items: center; padding: 14px 18px 12px 20px; border-bottom: 1px solid var(--wi-border);}
#st-wooder .slip-kicker{font-size: 12px; font-weight: 800; letter-spacing: .1em; text-transform: uppercase; color: var(--wi-muted);}
#st-wooder .slip-kicker .sport{color: var(--wi-accent);}
#st-wooder .slip-title{font-size: 17px; font-weight: 800; letter-spacing: -0.01em; text-transform: uppercase; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;}
#st-wooder .slip-result{grid-row: 1 / 3; grid-column: 2; display: flex; flex-direction: column; align-items: flex-end; gap: 6px;}
#st-wooder .stamp{font-size: 12px; font-weight: 800; letter-spacing: .12em; color: var(--wi-win); border: 1.5px solid var(--wi-win); border-radius: 6px; padding: 3px 8px; background: rgba(74, 222, 128, .08);}
#st-wooder .slip-hits{font-size: 13px; font-weight: 800; color: var(--wi-text);}
#st-wooder .slip-hits span{color: var(--wi-muted); font-weight: 600;}
#st-wooder .slip-game{display: flex; justify-content: space-between; gap: 12px; padding: 8px 18px 8px 20px; background: #0a0e0f; border-bottom: 1px solid var(--wi-border); font-size: 12px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: var(--wi-muted);}
#st-wooder .slip-game strong{color: var(--wi-text); font-weight: 800;}
#st-wooder .slip-table{width: 100%; border-collapse: collapse;}
#st-wooder .slip-table th{font-size: 12px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; color: #6f7c79; text-align: right; padding: 10px 10px 6px; white-space: nowrap;}
#st-wooder .slip-table th:first-child{text-align: left; padding-left: 20px;}
#st-wooder .slip-table th:last-child,#st-wooder .slip-table td:last-child{padding-right: 18px;}
#st-wooder .slip-table td{padding: 9px 10px; border-top: 1px solid #161c1e; text-align: right; font-size: 14px; white-space: nowrap;}
#st-wooder .slip-table td.leg{text-align: left; padding-left: 20px; white-space: normal;}
#st-wooder .slip-table tr:hover td{background: #121819;}
#st-wooder .leg-name{display: flex; align-items: center; gap: 8px; font-weight: 600; font-size: 14px;}
#st-wooder .leg-name::before{content: "✓"; display: inline-grid; place-items: center; width: 16px; height: 16px; flex-shrink: 0; border-radius: 50%; background: var(--wi-win); color: #07090a; font-size: 12px; font-weight: 800;}
#st-wooder .leg-mkt{display: block; font-size: 12px; color: var(--wi-muted); margin: 2px 0 0 24px; text-transform: uppercase; letter-spacing: .06em;}
#st-wooder .num-line{color: var(--wi-muted);}
#st-wooder .num-final{font-weight: 800;}
#st-wooder .clear{color: var(--wi-win); font-weight: 800;}
#st-wooder .clear.exact{color: var(--wi-pending); font-size: 12px; letter-spacing: .08em;}
#st-wooder .odds{color: var(--wi-muted); font-size: 13px;}
#st-wooder .meter{position: relative; width: 64px; height: 6px; border-radius: 3px; background: #1b2224; display: inline-block; vertical-align: middle;}
#st-wooder .meter::before{content: ""; position: absolute; inset: 0 auto 0 0; width: var(--act); border-radius: 3px; background: linear-gradient(90deg, rgba(74,222,128,.35), var(--wi-win));}
#st-wooder .meter::after{content: ""; position: absolute; top: -3px; bottom: -3px; left: var(--line); width: 2px; background: var(--wi-text); border-radius: 1px;}
#st-wooder .slip-foot{display: flex; justify-content: space-between; gap: 12px; padding: 10px 18px 12px 20px; border-top: 1px solid var(--wi-border); font-size: 12px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: var(--wi-muted);}
#st-wooder .slip-foot .tag-placed{color: var(--wi-accent);}
#st-wooder .wi-futures{padding:8px 28px}
#st-wooder .wi-futures ul{margin:0;padding:0;list-style:none}
#st-wooder .wi-future{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,2.4fr) 110px 80px;gap:20px;align-items:center;padding:14px 0;border-bottom:1px solid var(--wi-border)}
#st-wooder .wi-future:last-child{border-bottom:0}
#st-wooder .wi-future .name{display:flex;flex-direction:column;gap:2px}
#st-wooder .wi-future .name strong{font-size:16px;font-weight:600}
#st-wooder .wi-future .name span{font-size:13px;color:var(--wi-muted)}
#st-wooder .wi-bar{height:8px;border-radius:4px;background:var(--wi-border);overflow:hidden}
#st-wooder .wi-bar::before{content:"";display:block;height:100%;width:var(--pct,0%);border-radius:4px;background:var(--wi-accent)}
#st-wooder .wi-bar.close::before{background:var(--wi-win)}
#st-wooder .wi-future .progress{font-size:14px;color:var(--wi-muted);text-align:right}
#st-wooder .wi-future .price{font-size:14px;font-weight:600;text-align:right}
#st-wooder .wi-empty{border:1px dashed var(--wi-bstrong);border-radius:16px;padding:20px 24px;display:flex;flex-direction:column;gap:4px}
#st-wooder .wi-empty p{margin:0;font-size:14px;color:var(--wi-muted)}
#st-wooder .wi-empty p:first-child{font-size:16px;font-weight:600;color:var(--wi-text)}
#st-wooder .wi-verify{padding:20px 24px;border-radius:16px}
#st-wooder .wi-verify summary{cursor:pointer;list-style:none;display:flex;align-items:center;justify-content:space-between;font-size:16px;font-weight:600}
#st-wooder .wi-verify summary::-webkit-details-marker{display:none}
#st-wooder .wi-verify[open] summary svg{transform:rotate(180deg)}
#st-wooder .wi-verify ul{margin:16px 0 0;padding-left:20px;list-style:disc;display:flex;flex-direction:column;gap:8px;font-size:14px;line-height:1.55;color:var(--wi-muted)}
#st-wooder .wi-verify strong{color:var(--wi-text)}
#st-wooder #rpCmbFutWrap .rpwhead{display:none}
#st-wooder #rpWinCount{background:#0b6e5f;color:#fff;border-radius:8px;font-size:11px;font-weight:700;padding:1px 8px}
#st-wooder .wi-load{color:var(--wi-muted);font-size:13px;padding:6px 0}
#st-wooder>[data-filter="extras"] .rpsec:not(.wi-grid-2):not(:has(.rpnpick)){display:none}
#st-wooder>[data-filter="extras"]:has(#rpBatchIdeas:empty){display:none}
body.tab-wooder #st-ding:not(:has(.rpnpick)){display:none!important}
@media (max-width:760px){
#st-wooder .wi-title{font-size:32px}
#st-wooder .wi-live{padding:20px}
#st-wooder .wi-progress{align-items:flex-start}
#st-wooder .wi-leg{grid-template-columns:16px minmax(0,1fr) auto}
#st-wooder .wi-leg .game{grid-column:2/3;grid-row:2}
#st-wooder .wi-leg .result{grid-column:3;grid-row:1/3}
#st-wooder .wi-grid-2{grid-template-columns:minmax(0,1fr)}
#st-wooder .wi-futures{padding:4px 16px}
#st-wooder .wi-future{grid-template-columns:minmax(0,1fr) auto;gap:8px 16px}
#st-wooder .wi-bar{grid-column:1/-1;grid-row:2}
#st-wooder .wi-future .progress{grid-column:1;grid-row:3;text-align:left}
#st-wooder .wi-future .price{grid-column:2;grid-row:1}
#st-wooder .slip-table th:nth-child(4),#st-wooder .slip-table td:nth-child(4),#st-wooder .slip-table th:nth-child(6),#st-wooder .slip-table td:nth-child(6){display:none}
}
#st-wooder .wi-futcard{display:flex;flex-direction:column;gap:10px}
#st-wooder .wi-fut-title{font-size:15px;font-weight:700;color:var(--wi-text)}
</style><div class="sect rpkeep wi-head"><div class="wi-head-row"><div><h1 class="wi-title">Wooder Ice</h1><p class="wi-sub">Tickets reported by Wooder Ice, tracked against official finals. Separate from the RixPicks card and record.</p></div><a href="#how" class="wi-link">How we verify</a></div><div class="wi-chips" role="tablist" aria-label="Filter tickets"><button class="chip" type="button" role="tab" aria-selected="true" data-chip="all">All</button><button class="chip" type="button" role="tab" aria-selected="false" data-chip="live">Live</button><button class="chip" type="button" role="tab" aria-selected="false" data-chip="winners">Winners</button><button class="chip" type="button" role="tab" aria-selected="false" data-chip="futures">Futures ideas</button><button class="chip" type="button" role="tab" aria-selected="false" data-chip="record">Rolling record</button></div></div><section class="rpsec wi-section" data-filter="live" aria-labelledby="wi-live-h"><h2 id="wi-live-h" class="wi-h2">Live</h2><div id="rpTix" class="rpbox"><div class="wi-load">Loading&hellip;</div></div><script>(function(){var box=document.getElementById("rpTix");if(!box)return;function G(f,a,b){try{return window.rpLg[f](a,b);}catch(e){return null;}}var MNY=/\$\s?\d|fancash|\bto pay\b|\bpayout\b|\bstake\b|\bwager\b/i;function pubm(s){s=String(s==null?"":s);if(!MNY.test(s))return s;return s.split(" - ").filter(function(p){return !MNY.test(p);}).join(" - ").trim();}function esc(s){var M={"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"};return pubm(s).replace(/[&<>"]/g,function(c){return M[c];});}function dot(c){return "<span style=\"display:inline-block;width:7px;height:7px;border-radius:50%;background:"+c+";margin-right:6px;vertical-align:1px\"></span>";}function abPair(m){var N={WAS:"WSH"};var p=String(m||"").toUpperCase().split("-");if(p.length!==2)return null;var x=p[0].trim(),y=p[1].trim();return [N[x]||x,N[y]||y];}function statOf(sj,name,key){try{var tms=(sj.boxscore&&sj.boxscore.players)||[];var total=0,found=false;for(var t=0;t<tms.length;t++){var sts=tms[t].statistics||[];for(var q=0;q<sts.length;q++){var keys=sts[q].keys||[];var idx=[];for(var k=0;k<keys.length;k++){if(key==="__TD__"){if(/touchdowns$/i.test(keys[k])&&!/passing/i.test(keys[k]))idx.push(k);}else if(keys[k]===key)idx.push(k);}if(!idx.length)continue;var aths=sts[q].athletes||[];for(var a=0;a<aths.length;a++){if((((aths[a].athlete||{}).displayName)||"").toLowerCase()===String(name||"").toLowerCase()){found=true;for(var z=0;z<idx.length;z++){var v=parseInt((aths[a].stats||[])[idx[z]],10);if(!isNaN(v))total+=v;}}}}}return found?total:null;}catch(e){}return null;}function mSpec(m){m=String(m||"");var x;if(/anytime\s*td/i.test(m))return{td:true,label:"TD",target:1,key:"__TD__"};if(x=m.match(/(\d+)\+?\s*rushing\s*yards?/i))return{label:"rush yds",target:+x[1],key:"rushingYards"};if(x=m.match(/(\d+)\+?\s*passing\s*yards?/i))return{label:"pass yds",target:+x[1],key:"passingYards"};if(x=m.match(/(\d+)\+?\s*receiving\s*yards?/i))return{label:"rec yds",target:+x[1],key:"receivingYards"};if(x=m.match(/(\d+)\+?\s*receptions?/i))return{label:"rec",target:+x[1],key:"receptions"};if(x=m.match(/(\d+)\+?\s*passing\s*touchdowns?/i))return{label:"pass TD",target:+x[1],key:"passingTouchdowns"};return null;}function tS(spec,count,state,det){if(count==null&&(state==="in"||state==="post"))return dot("#8a8f98")+"<span style=\"color:#8a8f98\">Unavailable</span>";var cur=count;var got=(count!=null&&count>=spec.target);var txt=spec.td?(got?(spec.label+(cur>1?(" x"+cur):"")):("No "+spec.label+" yet")):(cur+"/"+spec.target+" "+spec.label);var badge=got?("<span style=\"background:#0b3d2e;color:#8ff0c8;font-weight:700;font-size:11px;border-radius:6px;padding:1px 6px\">"+cur+" of "+spec.target+" "+spec.label+" - CASHED</span>"):null;if(state==="post")return got?(dot("#0b6e5f")+badge+"<span style=\"color:#8a8f98\"> &middot; Final</span>"):(dot("#8a8f98")+"<span style=\"color:#8a8f98\">"+(spec.td?("No "+spec.label):txt)+" &middot; Final</span>");if(got)return dot("#0b6e5f")+badge;var dly=/delay|postpon|suspend/i.test(det||"");if(state==="in")return dly?(dot("#e8a13d")+"<span style=\"color:#b07708\">"+txt+" &middot; Delayed</span>"):(dot("#e8a13d")+"<span style=\"color:#b07708\">"+txt+"</span>");if(dly)return dot("#8a8f98")+"<span style=\"color:#8a8f98\">Delayed</span>";return "";}function paintPill(card){if(!card)return;var rows=card.querySelectorAll(".rptixtrk");if(!rows.length)return;var rw=card.querySelectorAll(".rpw-leg");var w=0,l=0,i3,states=[];for(i3=0;i3<rows.length;i3++){var g=rows[i3].__g||"";if(rw[i3]){var q=rw[i3].querySelector(".rpwl");if(q){if(q.classList.contains("hit"))g="won";else if(q.classList.contains("final"))g="lost";}}states[i3]=g;if(g==="won")w++;else if(g==="lost")l++;}var pill=card.querySelector(".wi-progress p"),t=rows.length;if(!pill)return;var segs=card.querySelectorAll(".wi-progress .seg");for(i3=0;i3<segs.length&&i3<states.length;i3++){var nc="seg"+(states[i3]==="won"?" won":"");if(segs[i3].className!==nc)segs[i3].className=nc;}var nh=(w+l===0)?"<span class=\"won-count\" style=\"color:#8a8f98\">Progress unavailable · tracking live</span>":("<span class=\"won-count\">"+w+" of "+t+" won</span>"+(w+l<t?"<span class=\"muted\"> · "+(t-w-l)+" to go</span>":""));if(pill.innerHTML!==nh)pill.innerHTML=nh;}function updTix(){fetch("slates/wooder_live.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){return r.ok?r.json():null;}).catch(function(){return null;}).then(function(lj){var llegs=(lj&&lj.live_legs)||[];function nrm(s){return String(s||"").toLowerCase().replace(/[^a-z0-9]+/g,"");}Array.prototype.forEach.call(document.querySelectorAll(".rptixtrk"),function(el){var fm=el.getAttribute("data-fm");if(!fm)return;var np=nrm(el.getAttribute("data-p")),nm=nrm(String(el.getAttribute("data-m")||"").replace(/\s*@\s*/g,"-"));var hit=null;llegs.forEach(function(l){if(hit)return;if(l.market!==fm)return;if(nrm(l.player)!==np)return;if(nm&&nrm(String(l.matchup||"").replace(/\s*@\s*/g,"-"))!==nm)return;hit=l;});if(!hit)return;el.__fed=true;var st=hit.game_state||"",det=hit.game_detail||"",pr2=hit.progress||"";if(st==="in"&&/^(Warmup|Pre-Game|Scheduled|Delayed Start)/i.test(det))st="pre";if(/[AP]M\s*(E|C|M|P)/i.test(det))det="";var g0="";var paintG=function(rp){(rp||[]).forEach(function(p){if(g0)return;if(p.market!==fm)return;if(nrm(p.label)!==np)return;if(nm&&nrm(String(p.matchup||"").replace(/\s*@\s*/g,"-"))!==nm)return;g0=(p.status==="won"||p.status==="lost")?p.status:"";});};var runG=function(){paintG(window.__rpRecPicks||[]);el.__g=g0||"";paintPill(el.closest("article"));if(g0){el.innerHTML=(g0==="won"?(dot("#0b6e5f")+"<b style=\"color:#0b6e5f\">Won &#10003;</b>"):(dot("#8a8f98")+"<span style=\"color:#8a8f98\">Lost</span>"))+(st==="post"?"<span style=\"color:#8a8f98\"> &middot; Final</span>":(det?"<span style=\"color:#8a8f98\"> &middot; "+esc(det)+"</span>":""));}else if(st==="post"){el.innerHTML=dot("#8a8f98")+(pr2?("<span style=\"color:#8a8f98\">"+esc(pr2)+"</span>"):"")+"<span style=\"color:#8a8f98\"> &middot; Final</span>";}else{el.innerHTML=dot(st==="in"?"#e8a13d":"#8a8f98")+(pr2?("<span style=\"color:"+(st==="in"?"#b07708":"#8a8f98")+"\">"+esc(pr2)+"</span>"):"")+(det?"<span style=\"color:#8a8f98\"> &middot; "+esc(det)+"</span>":"");}};if(window.__rpRecPicks){runG();}else{fetch("slates/wooder_record.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){return r.ok?r.json():null;}).then(function(rj){window.__rpRecPicks=(rj&&rj.picks)||[];runG();}).catch(function(){window.__rpRecPicks=[];runG();});}});fetch("https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(sb){var gm={};(sb.events||[]).forEach(function(ev){var cmp=(ev.competitions||[])[0]||{};var st=(cmp.status&&cmp.status.type)||{};var home=null,away=null;(cmp.competitors||[]).forEach(function(c){var o={ab:((c.team||{}).abbreviation||"").toUpperCase()};if(c.homeAway==="home")home=o;else away=o;});if(home&&away)gm[away.ab+"-"+home.ab]={state:st.state||"",eid:ev.id,det:(st.detail||st.shortDetail||"")};});var seen={};Array.prototype.forEach.call(document.querySelectorAll(".rptixtrk"),function(el){if(el.__fed)return;var pr=abPair(el.getAttribute("data-m"));var g=pr?gm[pr[0]+"-"+pr[1]]:null;if(!g){el.innerHTML="";return;}el.__st=g.state;el.__det=g.det;if(g.eid&&g.state!=="pre"){(seen[g.eid]=seen[g.eid]||[]).push(el);}else{var sp=mSpec(el.getAttribute("data-mkt"));el.innerHTML=sp?tS(sp,null,g.state,g.det):"";}});Object.keys(seen).forEach(function(eid){fetch("https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event="+eid+"&cb="+Date.now(),{cache:"no-store"}).then(function(r){return r.ok?r.json():null;}).then(function(sj){if(!sj)return;seen[eid].forEach(function(el){var sp=mSpec(el.getAttribute("data-mkt"));if(!sp){el.innerHTML="";return;}el.innerHTML=tS(sp,statOf(sj,el.getAttribute("data-p"),sp.key),el.__st,el.__det);});}).catch(function(){});});}).catch(function(){});});}function evNm(s){return String(s==null?"":s).toLowerCase().replace(/[^a-z0-9]/g,"");}function evStat(j,name,key){var res=null;((j.boxscore||{}).players||[]).forEach(function(tm){(tm.statistics||[]).forEach(function(g){var i=(g.keys||[]).indexOf(key);if(i<0)return;(g.athletes||[]).forEach(function(a){if(evNm((a.athlete||{}).displayName)!==evNm(name))return;var raw=(a.stats||[])[i];var v=Number(raw);if(!isFinite(v)&&typeof raw==="string"){var mm=raw.match(/^(\d+)\s*-/);if(mm)v=Number(mm[1]);}if(isFinite(v))res=v;});});});return res;}var EVL={points:"pts",rebounds:"reb",assists:"ast","threePointFieldGoalsMade-fieldGoalsAttempted":"3PT"};function evPaint(r,c,t){r.innerHTML=dot(c)+"<span style=\"color:"+(c==="#e8a13d"?"#b07708":c)+"\">"+esc(t)+"</span>";}function evTrk(t,l){var id=String(l.event_id||l.espn_event_id||""),k=G("leg",t,l),esp=k?(G("espn",k)||""):"";if(!/^\d+$/.test(id)||!esp||!l.stat_key||l.target==null||l.target===""||!isFinite(Number(l.target)))return "";return "<div class=\"rpevtrk\" data-eid=\""+esc(id)+"\" data-espn=\""+esc(esp)+"\" data-p=\""+esc(l.player||"")+"\" data-stat=\""+esc(l.stat_key)+"\" data-target=\""+esc(l.target)+"\" data-intended=\""+(l.intended_only?"1":"0")+"\" style=\"margin-top:1px;font-size:12px\"></div>";}function updEv(){var g={};Array.prototype.forEach.call(document.querySelectorAll(".rpevtrk"),function(r){var k=r.getAttribute("data-espn")+"|"+r.getAttribute("data-eid");(g[k]=g[k]||[]).push(r);});Object.keys(g).forEach(function(k){var esp=k.split("|")[0],id=k.split("|")[1],rs=g[k];if(!/^\d+$/.test(id)||!/^[a-z]+\/[a-z0-9.-]+$/.test(esp))return;fetch("https://site.api.espn.com/apis/site/v2/sports/"+esp+"/summary?event="+id,{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){var hd=(j&&j.header)||{};if(String(hd.id)!==id)throw 0;var ty=(((hd.competitions||[])[0]||{}).status||{}).type||{};rs.forEach(function(r){if(ty.state==="pre"){evPaint(r,"#8a8f98","Scheduled");return;}var st=r.getAttribute("data-stat"),v=evStat(j,r.getAttribute("data-p"),st);if(v==null){evPaint(r,"#8a8f98","Stats unavailable");return;}var tg=Number(r.getAttribute("data-target")),hit=v>=tg,fin=ty.state==="post";evPaint(r,hit?"#0b6e5f":(fin?"#8a8f98":"#e8a13d"),(r.getAttribute("data-intended")==="1"?"Intended selection only: ":"")+v+"/"+tg+" "+(EVL[st]||st)+(hit?" - CASHED (stat threshold)":"")+(fin?" - Final":" - Live"));});}).catch(function(){rs.forEach(function(r){evPaint(r,"#8a8f98","Stats unavailable");});});});}function startTrk(){updTix();setInterval(updTix,15000);updEv();setInterval(function(){if(!document.hidden)updEv();},60000);}fetch("slates/wooder_tickets.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){var tixAll=(j&&j.tickets)||[];function renderInto(bx,arr){if(!bx)return;if(!arr.length){bx.parentNode.style.display="none";return;}var h="",ups=[];arr.forEach(function(t,ti){(t.site_updates||[]).forEach(function(u){ups.push(u);});var lks=G("of",t)||[];var legs=t.legs||[];var wonN=0,lostN=0,i2;for(i2=0;i2<legs.length;i2++){if(legs[i2].status==="won")wonN++;else if(legs[i2].status==="lost")lostN++;}var segs="";for(i2=0;i2<legs.length;i2++){segs+='<span class="seg'+(legs[i2].status==="won"?" won":"")+'"></span>';}var meta=[];var lnames=G("names",lks)||lks||[];if(lnames.length)meta.push(esc(lnames.join(" · ")));if(t.date_label)meta.push(esc(t.date_label));if(/^PLACED/i.test(String(t.status||"")))meta.push("Placed");else if(t.status)meta.push(esc(t.status));else if(t.bought)meta.push("Placed");h+='<article class="card wi-live rpnpick"'+(lks.length?' data-rplg="'+lks.join(" ")+'"':"")+(ti>0?' style="margin-top:18px"':"")+'>'+'<div class="wi-live-top"><div>'+(meta.length?'<p class="card-meta">'+meta.join(" · ")+'</p>':"")+'<h3>'+(t.title_only?(t.title?esc(t.title):""):("Ticket "+(t.id||(ti+1))+(t.title?" · "+esc(t.title):"")))+'</h3></div>'+'<div class="wi-progress"><p>'+((wonN+lostN)===0?'<span class="won-count" style="color:#8a8f98">Progress unavailable · tracking live</span>':('<span class="won-count">'+wonN+' of '+legs.length+' won</span>'+(wonN+lostN<legs.length?'<span class="muted"> · '+(legs.length-wonN-lostN)+' to go</span>':"")))+'</p><div class="segs" aria-hidden="true">'+segs+'</div></div></div>'+'<ul class="wi-legs">'+legs.map(function(l,i){var fin=l.status||"";var cls=fin==="won"?"won":((fin==="lost"||fin==="void")?"lost":"pending");var res="";if(fin==="won")res="Won";else if(fin==="lost")res="Lost";else if(fin==="void")res="Void";return '<li class="wi-leg '+cls+'"><span class="dot" aria-hidden="true"></span><span class="pick">'+esc(l.player)+' <span class="wi-mkt">'+esc(l.market||"")+'</span></span><span class="game">'+esc(l.matchup||"")+(l.time?" · "+esc(l.time):"")+'</span><div class="result">'+(res?esc(res)+(l.final_label?" · "+esc(l.final_label):" · Final"):(evTrk(t,l)||('<div class="rptixtrk" data-p="'+esc(l.fp||l.player||"")+'" data-m="'+esc(l.matchup||"")+'" data-mkt="'+esc(l.market||"")+'" data-fm="'+esc(l.fm||"")+'"></div>')))+'</div>'+'</li>';}).join("")+'</ul></article>';});if(ups.length){h+="<div class=\"rpwhead\" style=\"margin-top:20px\">Site Update <span style=\"background:rgba(216,162,58,.18);color:#b07708;border-radius:8px;font-size:10px;font-weight:700;padding:1px 7px;vertical-align:3px\">PROPOSED &middot; NOT BOUGHT</span></div>";h+=ups.map(function(u){return "<div style=\"margin-top:8px;border:1px dashed rgba(216,162,58,.6);border-radius:10px;padding:8px 10px\">"+"<div style=\"font-size:11px;font-weight:700;letter-spacing:.09em;text-transform:uppercase;color:#b07708\">"+esc(u.label||"Wooder Ice site update")+"</div>"+(u.note?"<div style=\"font-size:12px;color:#8a8f98;margin-top:3px\">"+esc(u.note)+"</div>":"")+(u.items||[]).map(function(it){return "<div style=\"font-size:13px;margin-top:5px\">"+(it.proposed?"<span style=\"background:rgba(216,162,58,.18);color:#b07708;border-radius:8px;font-size:10px;font-weight:700;padding:1px 7px;margin-right:8px;vertical-align:1px;letter-spacing:.04em\">PROPOSED</span>":"")+"<b>"+esc(it.player||"")+"</b> <span style=\"color:#8a8f98\">"+esc(it.market||"")+(it.matchup?" &middot; "+esc(it.matchup):"")+(it.time?" &middot; "+esc(it.time):"")+(it.status?" &middot; "+esc(it.status):"")+"</span>"+(it.kalshi&&it.kalshi.url?" <a class=\"chip\" style=\"background:#e6f9f3;border-color:#e6f9f3;color:#0a7c5c;font-size:11px;padding:2px 10px\" href=\""+esc(it.kalshi.url)+"\" target=\"_blank\" rel=\"noreferrer\">KAL "+esc(it.kalshi.american||"")+"</a>":"")+"</div>";}).join("")+"</div>";}).join("");}bx.innerHTML=h;Array.prototype.forEach.call(bx.querySelectorAll("article"),function(card0){var lb=card0.querySelector(".wi-legs");if(lb&&!card0.__pillObs){card0.__pillObs=1;new MutationObserver(function(){paintPill(card0);}).observe(lb,{childList:true,subtree:true,characterData:true});}paintPill(card0);});}renderInto(box,tixAll);startTrk();}).catch(function(){box.parentNode.style.display="none";});})();</script></section><section class="rpsec wi-section" data-filter="winners" aria-labelledby="wi-win-h"><div id="rpWinWrap" class="rpwinsec wi-section" style="display:none"><div class="wi-section-head"><h2 id="wi-win-h" class="wi-h2">Recent winners</h2><div class="wi-win-stats" id="rpWinStats"></div></div><div id="rpWinBox" class="wi-grid-2 tight"></div></div><script>(function(){var wrap=document.getElementById('rpWinWrap'),box=document.getElementById('rpWinBox'),stt=document.getElementById('rpWinStats');if(!wrap||!box)return;wrap.style.display='none';var MNY=/\$\s?\d|fancash|\bto pay\b|\bpayout\b|\bstake\b|\bwager\b/i;function esc(s){var M={'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'};return String(s==null?'':s).replace(/[&<>"]/g,function(c){return M[c];});}function p(s){s=String(s==null?'':s);return MNY.test(s)?'':s;}function sgn(n){return n>0?'+'+n:(n<0?'\u2212'+Math.abs(n):'0');}function okCard(c){if(!c||!Array.isArray(c.legs)||!c.legs.length)return false;var sel=c.selection_only===true&&c.placement==='not_placed'&&c.result==='won'&&c.grade_basis==='verified_selection_stats';if(c.selection_only===true&&!sel)return false;return c.legs.every(function(l){return l.threshold_met===true&&(sel||l.kalshi_result==='yes');});}function num(v){return typeof v==='number'&&isFinite(v);}function multi(c){var m={};for(var i=0;i<c.legs.length;i++){m[c.legs[i].matchup||'']=1;}return Object.keys(m).length>1;}function row(l,mg){var mk=esc(p(l.mkt||l.market));if(mg&&l.matchup)mk+=' &middot; '+esc(p(l.matchup));if(l.score)mk+=' &middot; '+esc(p(l.score));var line=l.line!=null?esc(p(l.line)):'&mdash;',fin=l.final!=null?esc(p(l.final)):'&mdash;';var mt='<span class="num-line">&mdash;</span>',df='<td class="odds">&mdash;</td>';if(num(l.diff)){df=l.diff===0?'<td class="clear exact">EXACT</td>':'<td class="clear">'+sgn(l.diff)+'</td>';}if(num(l.line_n)&&num(l.final_n)){var sc=Math.max(l.line_n,l.final_n)*1.25;if(sc>0)mt='<span class="meter" style="--line:'+Math.round(l.line_n/sc*100)+'%;--act:'+Math.round(l.final_n/sc*100)+'%"></span>';}var kr=l.kal_ref?esc(p(l.kal_ref)):'&mdash;';return '<tr><td class="leg"><span class="leg-name">'+esc(p(l.name||l.player))+'</span><span class="leg-mkt">'+mk+'</span></td><td class="num-line">'+line+'</td><td class="num-final">'+fin+'</td><td>'+mt+'</td>'+df+'<td class="odds">'+kr+'</td></tr>';}function slip(c){var n=c.legs.length,mg=multi(c),yes=0;for(var i=0;i<n;i++){if(c.legs[i].kalshi_result==='yes')yes++;}var kick=(c.sport?'<span class="sport">'+esc(p(c.sport))+'</span> &middot; ':'')+n+'-leg parlay';var gm=[];if(c.game_date)gm.push(esc(p(c.game_date)));if(c.game_label)gm.push(esc(p(c.game_label)));var strip='';if(gm.length||c.final_strip){strip='<div class="slip-game"><span>'+gm.join(' &middot; ')+'</span><span>'+(c.final_strip?'Final <strong>'+esc(p(c.final_strip))+'</strong>':'')+'</span></div>';}var placed=/^PLACED/i.test(String(c.status||''));return '<article class="slip"><div class="slip-head"><p class="slip-kicker">'+kick+'</p><h3 class="slip-title">'+esc(p(c.short_title||c.title))+'</h3><div class="slip-result"><span class="stamp">WON</span><span class="slip-hits">'+n+'/'+n+' <span>legs</span></span></div></div>'+strip+'<table class="slip-table"><thead><tr><th>Leg</th><th>Line</th><th>Final</th><th>Margin</th><th>+/-</th><th>KAL ref</th></tr></thead><tbody>'+c.legs.map(function(l){return row(l,mg);}).join('')+'</tbody></table><div class="slip-foot"><span class="tag-placed">'+(c.selection_only===true?'Not placed':(placed?'Placement reported &middot; Wooder Ice':''))+'</span><span>'+(c.selection_only===true?'Verified selection':'Kalshi YES &times;'+yes)+'</span></div></article>';}fetch('slates/recent_winners.json?cb='+Date.now(),{cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){var w=((j&&j.winners)||[]).filter(okCard).slice(0,4);if(!w.length)return;var legs=0;for(var i=0;i<w.length;i++)legs+=w[i].legs.length;box.innerHTML=w.map(slip).join('');if(stt)stt.innerHTML='<span><b>'+w.length+'</b> '+(w.length>1?'verified winners':'verified winner')+'</span><span><b>'+legs+'/'+legs+'</b> legs hit</span>';wrap.style.display='';}).catch(function(){});})();</script></section><section class="rpsec wi-section" data-filter="futures" aria-labelledby="wi-fut-h"><div class="wi-section-head"><h2 id="wi-fut-h" class="wi-h2">Futures ideas <small id="wiFutSmall">· Not bought</small></h2><p id="wiFutSub"></p></div><div class="rpsec" style="margin-top:14px;border:1px solid rgba(11,110,95,.45);border-radius:12px;padding:11px 12px"><div class="rpwhead">Same Game Parlays</div><div id="rpCmb" class="rpbox"></div></div><div id="rpCmbFutWrap" hidden><div id="rpCmbFut"></div></div><script>(function(){var box=document.getElementById("rpCmb");if(!box)return;function G(f,a,b){try{return window.rpLg[f](a,b);}catch(e){return null;}}function esc(s){var M={"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"};return String(s==null?"":s).replace(/[&<>"]/g,function(c){return M[c];});}function rpFeedWire(box){if(!box.querySelector(".rpfeedtrk"))return;function norm(s){return String(s||"").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/[^a-z ]/g,"").trim();}function paint(){if(typeof rpTicketFeed!=="function")return;rpTicketFeed().then(function(j){var legs={};((j&&j.tickets)||[]).forEach(function(t){(t.legs||[]).forEach(function(l){legs[norm(l.player&&l.player.name)]=l;});});Array.prototype.forEach.call(box.querySelectorAll(".rpfeedtrk"),function(el){var l=legs[norm(el.getAttribute("data-p"))];if(!l)return;var txt,sty="color:#8a8f98;font-size:11px";if(l.status==="pre"){txt="";}else if(l.current==null){txt="Unavailable";}else{var sfx=l.kind==="pitcher_strikeouts"?" Ks":(l.kind==="batter_hits"?" Hit":(l.kind==="batter_home_run"?" HR":""));var num=l.current+(l.threshold!=null?(" of "+l.threshold):"")+sfx;if(l.status==="hit"){txt=num+" - CASHED";sty="background:#0b3d2e;color:#8ff0c8;font-weight:700;font-size:11px;border-radius:6px;padding:1px 6px";}else if(l.status==="pending"){txt=num;}else if(l.status==="final_miss"){txt="Missed \u00b7 Final "+num;sty="background:rgba(229,72,77,.15);color:#ff8a8e;font-weight:700;font-size:11px;border-radius:6px;padding:1px 6px";}else{txt="Unavailable";}}el.innerHTML="<span style=\""+sty+"\">"+esc(txt)+"</span>";});}).catch(function(){});}if(typeof rpTicketFeed==="function"){paint();setInterval(paint,15000);return;}var s=document.createElement("script");s.src="ticket-feed.js";s.onload=function(){paint();setInterval(paint,15000);};document.head.appendChild(s);}var rpCmbRan=false;function rpCmbGo(){if(rpCmbRan)return;rpCmbRan=true;var ydP=fetch("slates/nfl_rec_yards.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){return r.ok?r.json():null;}).catch(function(){return null;});Promise.all([fetch("slates/wooder_combos.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}),ydP]).then(function(a){var j=a[0],YD=a[1];"""
r'function ydTxt(n,t){var ok=YD&&YD.players&&YD.fetched_at&&(Date.now()-Date.parse(YD.fetched_at)<172800000);var p=ok&&YD.players[n];var y=p&&p.yards;if(typeof y!=="number"||!isFinite(y)||y<0)return "Unavailable";return y+"/"+t+" yards";}'
r"""var cs=((j&&j.combos)||[]).filter(rpComboFresh);var fbox=document.getElementById("rpCmbFut"),fs=[];if(fbox&&fbox!==box){fs=cs.filter(function(c){return c&&c.futures===true;});cs=cs.filter(function(c){return !(c&&c.futures===true);});}var R=function(c,i){if(c&&c.type==="idea"){return "<div class=\"rpnpick\""+(G("attr",c)||"")+">"+"<div class=\"rpwhead\">"+esc(c.title||"Idea")+" <span style=\"background:rgba(216,162,58,.18);color:#b07708;border-radius:8px;font-size:10px;font-weight:700;padding:1px 7px;vertical-align:2px;letter-spacing:.05em\">"+esc(c.badge||"IDEA · NOT BOUGHT")+"</span></div>"+"<div style=\"font-size:11px;color:#8a8f98;margin-top:2px\">"+esc(c.matchup||"")+(c.time?" &middot; "+esc(c.time):"")+"</div>"+(c.legs||[]).map(function(l,li){var px=l.yds!=null?"<span style=\"font-size:12px;font-weight:700;color:#8a8f98;white-space:nowrap\">"+esc(ydTxt(l.player,l.yds))+"</span>":l.unavailable?"<span style=\"color:#b07708;font-size:11px;font-weight:700;white-space:nowrap\">UNAVAILABLE on DK Predictions &amp; Kalshi</span>":("<span style=\"font-size:12px;color:#8a8f98;white-space:nowrap\">"+(l.dk?"DK "+esc(l.dk):"")+(l.dk&&l.kalshi?" &middot; ":"")+(l.kalshi?"KAL "+esc(l.kalshi):"")+(l.kalshi_note?(l.dk||l.kalshi?" &middot; ":"")+esc(l.kalshi_note):"")+"</span>");return "<div style=\"display:flex;justify-content:space-between;gap:10px;align-items:baseline;font-size:13px;margin-top:6px\"><span>"+(li+1)+". <b>"+esc(l.player)+"</b> "+esc(l.market)+(l.tag?" <span style=\"color:#0a7c5c;font-size:11px;font-weight:700\">"+esc(l.tag)+"</span>":"")+"</span>"+px+"</div>"+"<div class=\"rpfeedtrk\" data-p=\""+esc(l.player||"")+"\"></div>"+(l.unavailable?"":"<div class=\"rptixtrk\" data-p=\""+esc(l.fp||l.player||"")+"\" data-m=\""+esc(c.matchup||"")+"\" data-mkt=\""+esc(l.market||"")+"\" data-fm=\""+esc(l.fm||"")+"\" style=\"margin-top:1px;font-size:12px\"></div>");}).join("")+((c.legs||[]).some(function(l){return l.yds!=null;})&&YD&&YD.fetched_at?"<div style=\"font-size:10px;color:#8a8f98;margin-top:6px\">Yards: "+esc(YD.source||"ESPN")+", as of "+esc(new Date(Date.parse(YD.fetched_at)).toLocaleString("en-US",{timeZone:"America/Los_Angeles",month:"short",day:"numeric",hour:"numeric",minute:"2-digit"}))+" PT</div>":"")+(c.estimate?"<div style=\"font-size:12px;margin-top:8px\">"+esc(c.estimate)+"</div>":"")+"</div>";}return "<a class=\"rpnpick\""+(G("attr",c)||"")+" style=\"display:block;text-decoration:none;color:inherit\" href=\""+esc(c.url)+"\" target=\"_blank\" rel=\"noreferrer\">"+"<div style=\"display:flex;justify-content:space-between;align-items:baseline\"><b>"+(i+1)+". "+esc((c.legs||[]).join(" + "))+"</b><span style=\"color:#0a7c5c;font-size:11px;font-weight:700;white-space:nowrap\">KAL &#8250;</span></div>"+"<div style=\"font-size:12px;color:#8a8f98;margin-top:2px\">"+esc(c.matchup||"")+(c.time?" &middot; "+esc(c.time):"")+"</div>"+"</a>";};if(fs.length){var ydOk=YD&&YD.players&&YD.fetched_at&&(Date.now()-Date.parse(YD.fetched_at)<172800000);var RF=function(c){return '<div class="card wi-futures wi-futcard"'+(G("attr",c)||"")+'><ul>'+(c.legs||[]).map(function(l){var pp=ydOk&&YD.players[l.player];var y=pp&&pp.yards;var hasY=(typeof y==="number"&&isFinite(y)&&y>=0);var tg=(typeof l.yds==="number"&&l.yds>0)?l.yds:null;var pct=(hasY&&tg)?Math.min(100,Math.round(y/tg*100)):0;return '<li class="wi-future"><span class="name"><strong>'+esc(l.player)+'</strong><span>'+esc(String(l.market||'').replace(/\s*regular season receiving yards/i,' yards'))+'</span></span><span class="wi-bar'+(pct>=90?' close':'')+'" style="--pct: '+pct+'%" aria-hidden="true"></span><span class="progress">'+(hasY&&tg?(y+' / '+tg):'Unavailable')+'</span><span class="price">'+(l.unavailable?'UNAVAILABLE':esc(String(l.kalshi||'').replace(/^-/,'\u2212')))+'</span></li>';}).join('')+'</ul></div>';};fbox.innerHTML=fs.map(RF).join("");fbox.parentNode.hidden=false;var _sm=document.getElementById("wiFutSmall");if(_sm)_sm.textContent="\u00b7 "+(((fs[0]&&fs[0].badge)||"IDEA \u00b7 NOT BOUGHT").replace(/^IDEA \u00b7 /,"").toLowerCase().replace(/^./,function(ch){return ch.toUpperCase();}));var _sb=document.getElementById("wiFutSub");if(_sb){var _l0=(fs[0]&&fs[0].legs&&fs[0].legs[0])||{},_pa=_l0.price_asof?Date.parse(_l0.price_asof):NaN,_pt=isNaN(_pa)?"":new Date(_pa).toLocaleString("en-US",{timeZone:"America/Los_Angeles",month:"short",day:"numeric",hour:"numeric",minute:"2-digit"})+" PT";_sb.textContent=(/receiving yards/i.test((fs[0]&&fs[0].title)||"")?"NFL receiving yards":((fs[0]&&fs[0].matchup)||"Futures"))+" \u00b7 "+(ydOk?("ESPN totals as of "+new Date(Date.parse(YD.fetched_at)).toLocaleString("en-US",{timeZone:"America/Los_Angeles",month:"short",day:"numeric"})):"ESPN totals unavailable")+(_pt?" \u00b7 Kalshi prices as of "+_pt:"");}}if(!cs.length){box.parentNode.style.display="none";return;}box.innerHTML=cs.map(R).join("");rpFeedWire(box);}).catch(function(){box.parentNode.style.display="none";});}if(document.readyState==="complete"){setTimeout(rpCmbGo,0);}else if(window.addEventListener){window.addEventListener("load",function(){setTimeout(rpCmbGo,0);});}setTimeout(rpCmbGo,4000);})();</script></section>"""
+r"""<style id="rpWiCardCss">body.tab-wooder #st-ding .card{background:var(--wi-surface);border:1px solid var(--wi-border);border-radius:20px}
body.tab-wooder #st-ding .card-meta{font-size:13px;font-weight:600;color:var(--wi-muted);margin:0 0 6px}
body.tab-wooder #st-ding .wi-live{padding:32px;display:flex;flex-direction:column;gap:24px}
body.tab-wooder #st-ding .wi-live-top{display:flex;align-items:flex-start;justify-content:space-between;gap:24px;flex-wrap:wrap}
body.tab-wooder #st-ding .wi-live h3{font-size:24px;font-weight:800;letter-spacing:-.02em;margin:0}
body.tab-wooder #st-ding .wi-legs{border-top:1px solid var(--wi-border);margin:0;padding:0;list-style:none}
body.tab-wooder #st-ding .wi-leg{display:grid;grid-template-columns:24px minmax(0,2fr) minmax(0,1.4fr) minmax(0,1.4fr);gap:16px;align-items:center;padding:14px 0;border-bottom:1px solid var(--wi-border)}
body.tab-wooder #st-ding .wi-leg .dot{width:10px;height:10px;border-radius:50%;background:var(--wi-bstrong)}
body.tab-wooder #st-ding .wi-leg .pick{font-size:16px;font-weight:600}
body.tab-wooder #st-ding .wi-leg .wi-mkt{font-weight:400;color:var(--wi-muted);font-size:14px}
body.tab-wooder #st-ding .wi-leg .game{font-size:14px;color:var(--wi-muted)}
body.tab-wooder #st-ding .wi-leg .result{font-size:14px;font-weight:600;text-align:right}
body.tab-wooder #st-ding .wi-leg .result .rptixtrk,body.tab-wooder #st-ding .wi-leg .result .rpevtrk{font-size:12px;font-weight:400}
body.tab-wooder #st-ding .wi-leg.won .dot{background:var(--wi-win)}
body.tab-wooder #st-ding .wi-leg.won .result{color:var(--wi-win)}
body.tab-wooder #st-ding .wi-leg.pending .dot{background:var(--wi-pending)}
body.tab-wooder #st-ding .wi-leg.pending .result{color:var(--wi-pending)}
body.tab-wooder #st-ding .wi-leg.lost .dot{background:#8a8f98}
body.tab-wooder #st-ding .wi-leg.lost .result{color:#8a8f98}
body.tab-wooder #st-ding .wi-leg .wi-legnote{grid-column:2/-1;font-size:12px;color:var(--wi-muted)}
body.tab-wooder #st-ding{--wi-surface:#101415;--wi-border:#1d2426;--wi-bstrong:#2a3335;--wi-text:#f2f5f4;--wi-muted:#a7b4b1;--wi-accent:#3bebf5;--wi-win:#4ade80;--wi-pending:#f5b94a;font-family:Inter,-apple-system,system-ui,sans-serif}
body.tab-wooder #st-ding>.rpsec{margin-top:0!important}
body.tab-wooder #st-ding .sect,body.tab-wooder #st-ding .lghead{display:none}
.rpWiHost{border:0!important;padding:0!important;margin-top:0!important}
.rpWiHost>.rpwhead,.rpWiHost>.lghead{display:none}
body.tab-wooder #st-ding>.rpsec>div{border:0!important;padding:0!important}
#st-wooder .wi-live .chips,body.tab-wooder #st-ding .wi-live .chips{margin-top:4px;display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end}
#st-wooder .wi-leg .result .uo,body.tab-wooder #st-ding .wi-leg .result .uo{color:var(--wi-text)}
#st-wooder .wi-leg .pick{border:0!important;background:none!important;box-shadow:none!important;padding:0!important;margin:0!important;min-width:0;display:block}
#st-wooder .wi-leg .result .uo{display:block}
#st-wooder .wi-leg .result .odds{font-size:14px;font-weight:600;color:var(--wi-text);margin:0}
#st-wooder .wi-leg .dot{border:0!important;min-width:10px}
body.tab-wooder #st-ding .wi-leg .pick{border:0!important;background:none!important;box-shadow:none!important;padding:0!important;margin:0!important;min-width:0;display:block}
body.tab-wooder #st-ding .wi-leg .result .uo{display:block}
body.tab-wooder #st-ding .wi-leg .result .odds{font-size:14px;font-weight:600;color:var(--wi-text);margin:0}
body.tab-wooder #st-ding .wi-leg .dot{border:0!important;min-width:10px}
@media (max-width:760px){body.tab-wooder #st-ding .wi-live{padding:20px}body.tab-wooder #st-ding .wi-leg{grid-template-columns:16px minmax(0,1fr) auto}body.tab-wooder #st-ding .wi-leg .game{grid-column:2/3;grid-row:2}body.tab-wooder #st-ding .wi-leg .result{grid-column:3;grid-row:1/3}}
#st-wooder .wi-empty[hidden]{display:none!important}
#st-wooder .wi-legs .wi-group,body.tab-wooder #st-ding .wi-legs .wi-group{list-style:none;padding:14px 0 6px;font-size:12px;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:var(--wi-muted);border-bottom:1px solid var(--wi-border)}
body.tab-wooder :has(>#st-wooder){display:flex!important;flex-direction:column;gap:48px}
body.tab-wooder #st-wooder,body.tab-wooder #st-ding{display:contents!important}
body.tab-wooder #st-ding:not(:has(.rpnpick)){display:none!important}
body.tab-wooder :has(>#st-wooder)>:not(#st-wooder):not(#st-ding){order:99}
body.tab-wooder #st-wooder>.wi-verify{order:7}
body.tab-wooder #st-ding>.rpsec{order:6}
.rpWiHost>[id$="Head"]{padding:0 0 12px}
.rpWiHost>[id$="Head"] div{font-size:13px!important;font-weight:600!important;color:var(--wi-muted)!important;letter-spacing:normal!important;margin:0!important;min-height:0!important}
</style>
<script>(function(){var IDS=["rpNfl","rpNight","rpNightSgp","rpFtd","rpDing"];
function hasC(n,c){return (" "+(n.className||"")+" ").indexOf(" "+c+" ")>-1;}function txt(n){return n?(n.textContent||"").split(String.fromCharCode(10)).join(" ").split(" ").filter(Boolean).join(" "):"";}
function hostTitle(box){var p=box.parentNode,h=null;if(!p)return "";var c=p.children;for(var i=0;i<c.length;i++){if(c[i]===box)break;if(hasC(c[i],"rpwhead")||hasC(c[i],"lghead"))h=c[i];}return h?txt(h):"";}
function leg(pk){var li=document.createElement("li");li.className="wi-leg rpnpick";var d=document.createElement("span");d.className="dot";d.setAttribute("aria-hidden","true");li.appendChild(d);
var nm=pk.querySelector(".pick-head .name");var pick=document.createElement("span");pick.className="pick";if(nm){pick.innerHTML=nm.innerHTML;}else{pick.textContent=txt(pk.querySelector(".pick-head"));}
li.appendChild(pick);var g=document.createElement("span");g.className="game";var subs=pk.querySelectorAll(".sub");var gt="";for(var i=0;i<subs.length;i++){if(!hasC(subs[i],"rpntrk")&&!gt){gt=txt(subs[i]);}}g.textContent=gt;li.appendChild(g);
var r=document.createElement("div");r.className="result";var uo=pk.querySelector(".uo");if(uo)r.appendChild(uo);var tr=pk.querySelectorAll(".rpntrk,.rptixtrk");for(i=0;i<tr.length;i++)r.appendChild(tr[i]);var ch=pk.querySelector(".chips");if(ch)r.appendChild(ch);li.appendChild(r);
for(i=0;i<pk.attributes.length;i++){var a=pk.attributes[i];if(a.name==="class"||a.name==="style")continue;li.setAttribute(a.name,a.value);}
return li;}
function conv(box){if(!box||!box.querySelector(":scope > .rpnpick, :scope > * > .rpnpick"))return;var p=box.parentNode,ht=hostTitle(box),kids=Array.prototype.slice.call(box.children),meta="",i,used=[],first=null;
var art=document.createElement("article");art.className="card wi-live";var top=document.createElement("div");top.className="wi-live-top";var w=document.createElement("div");var mp=document.createElement("p");mp.className="card-meta";w.appendChild(mp);var h=document.createElement("h3");h.textContent=ht||"Picks";w.appendChild(h);top.appendChild(w);art.appendChild(top);var ul=document.createElement("ul");ul.className="wi-legs";art.appendChild(ul);
for(i=0;i<kids.length;i++){var k=kids[i];if(hasC(k,"rpnpick")){ul.appendChild(leg(k));used.push(k);if(!first)first=k;}else if((hasC(k,"sect")||hasC(k,"rpwhead"))&&txt(k)){var g=document.createElement("li");g.className="wi-group";g.textContent=txt(k);ul.appendChild(g);used.push(k);if(!first)first=k;}else if(!meta&&!first&&txt(k)){meta=txt(k);used.push(k);}}
if(!ul.querySelector(".wi-leg"))return;
mp.textContent=meta;if(!meta)mp.style.display="none";
box.insertBefore(art,first);for(i=0;i<used.length;i++){if(used[i].parentNode===box)box.removeChild(used[i]);}
if(p)p.classList.add("rpWiHost");}
function run(box){if(!box||box.__wi)return;box.__wi=1;try{conv(box);}catch(e){}box.__wi=0;}
function init(){IDS.forEach(function(id){var b=document.getElementById(id);if(!b)return;run(b);if(window.MutationObserver){new MutationObserver(function(){if(b.__wi)return;run(b);}).observe(b,{childList:true});}});}if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();})();</script>

<section class="rpsec wi-section" data-filter="extras" aria-label="Coming up"><div class="wi-grid-2 rpsec"><div class="wi-empty" id="wiTdEmpty"><p>Anytime TD scorers</p><p>Day and night slates post on Sundays.</p></div><div class="wi-empty" id="wiDingEmpty"><p>Dingers only</p><p>Posts on days with MLB games.</p></div></div><div class="rpsec" style="border:1px dashed rgba(127,127,127,.35);border-radius:12px;padding:11px 12px"><div id="rpNflHead"></div><div class="rpwhead">Anytime TD Scorers</div><div id="rpNfl"><div style="color:#8a8f98;font-size:13px;padding:6px 0">Loading&hellip;</div></div></div><style>.rpnpick{padding:12px 0;border-top:1px solid #e4e2de}.rpwhead{font-size:20px;font-weight:800;letter-spacing:.05em;margin:0 0 2px}@media (prefers-color-scheme:dark){.rpnpick{border-top-color:#2a2a2e}}</style><script>(function(){var box=document.getElementById("rpNfl");if(!box)return;function esc(s){var M={"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"};return String(s==null?"":s).replace(/[&<>"]/g,function(c){return M[c];});}function okUrl(u){return (typeof u==="string")&&/^https:\/\/([a-z0-9-]+\.)*(draftkings\.com|kalshi\.com)(\/[A-Za-z0-9\-._~:/?&=%,+@!$()*;]*)?$/i.test(u)?u:null;}function chip(bk,label,url,pm){if(!url)return "";var a=" data-bk=\""+bk+"\" data-book=\""+bk+"\" data-sb=\""+esc(url)+"\"";if(pm)a+=" data-pm=\""+esc(pm)+"\"";return "<span class=\"chip rpnontap\""+a+">"+esc(label)+"</span>";}function ptLabel(iso){try{return new Date(iso).toLocaleString("en-US",{timeZone:"America/Los_Angeles",weekday:"short",hour:"numeric",minute:"2-digit"})+" PT";}catch(e){return "";}}var RPCHIPS={},RP_CARDED_TM="";function RPKEY(p2,t2){return((p2||"")+"|"+(t2||"")).toLowerCase();}function rpPT(s){return String(s==null?"":s).replace(/(\d{1,2}):(\d{2}) ([AP])M E[DS]T/g,function(m,h,mi,ap){var h24=(parseInt(h,10)%12)+(ap==="P"?12:0);h24=(h24+21)%24;var ap2=h24<12?"AM":"PM";return (h24%12||12)+":"+mi+" "+ap2+" PT";});}function trkHtml(l,g){if(!g)return"";var dot=function(c){return"<span style=\"display:inline-block;width:7px;height:7px;border-radius:50%;background:"+c+";margin-right:6px;vertical-align:1px\"></span>";};var sc=(g.score&&g.status!=="pre")?(" &middot; "+esc(g.score)):"";if(g.status==="pre")return dot("#8a8f98")+"<span style=\"color:#8a8f98\">"+esc(rpPT(g.detail)||"Upcoming")+"</span>";var td=l.td_scored?("<b style=\"color:#0b6e5f\">TD"+(l.td_count>1?(" x"+l.td_count):"")+" &#10003;</b>"):null;if(g.status==="post")return td?(dot("#0b6e5f")+td+"<span style=\"color:#8a8f98\"> &middot; Final"+sc+"</span>"):(dot("#8a8f98")+"<span style=\"color:#8a8f98\">No TD &middot; Final"+sc+"</span>");return td?(dot("#0b6e5f")+td+"<span style=\"color:#8a8f98\"> &middot; "+esc(rpPT(g.detail)||"Live")+sc+"</span>"):(dot("#e8a13d")+"<span style=\"color:#b07708\">Live - no TD yet</span><span style=\"color:#8a8f98\"> &middot; "+esc(rpPT(g.detail)||"")+sc+"</span>");}function updTrk(){fetch("slates/nfl_live.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){cdFrom(j);var gm={};(j.games||[]).forEach(function(g){gm[g.espn_event_id]=g;});(j.legs||[]).forEach(function(l){var el=document.querySelector("[data-trk=\""+RPKEY(l.player,l.team)+"\"]");if(el)el.innerHTML=trkHtml(l,gm[l.espn_event_id]);});}).catch(function(){});}function updChips(){var apply=function(quotes){document.querySelectorAll("[data-trk]").forEach(function(trk){var kc=RPCHIPS[trk.getAttribute("data-trk")];if(!kc)return;var row=trk.closest(".rpnpick");if(!row)return;var chs=row.querySelectorAll("[data-book=\"KAL\"]");for(var i=0;i<chs.length;i++){if(chs[i].querySelector("[data-book]"))continue;var q=kc.ticker?quotes[kc.ticker]:null;var lbl=null,fin=q&&q.status&&q.status!=="active";var qok=false;if(q&&q.status==="active"&&typeof q.yes_ask==="number"&&q.yes_ask>=1&&q.yes_ask<=99&&q.quoted_at){try{var qa=Date.now()-Date.parse(q.quoted_at);qok=qa>=0&&qa<=21600000;}catch(e){}}if(qok)lbl="KAL "+rpAml(q.yes_ask);else if(fin)lbl="KAL Final";else if(RP_CARDED_TM)lbl="KAL "+rpAml(kc.ask_c)+" \u00b7 "+RP_CARDED_TM;if(!lbl){chs[i].style.display="none";continue;}chs[i].style.display="";if(chs[i].textContent!==lbl)chs[i].textContent=lbl;if(fin){chs[i].removeAttribute("data-sb");}else{var sb=okUrl(kc.url);if(sb)chs[i].setAttribute("data-sb",sb);}}});};fetch("https://rixpicks-feeds.itsdardanr.workers.dev/feeds/nfl_kalshi_quotes.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){return r.ok?r:fetch("slates/nfl_kalshi_quotes.json?cb="+Date.now(),{cache:"no-store"});},function(){return fetch("slates/nfl_kalshi_quotes.json?cb="+Date.now(),{cache:"no-store"});}).then(function(r){return r.ok?r.json():null;}).then(function(qj){var fresh=false;try{var age=Date.now()-Date.parse(qj.quoted_at);fresh=qj&&qj.quoted_at&&age>=0&&age<=600000;}catch(e){}apply((fresh&&qj&&qj.quotes)||{});}).catch(function(){apply({});});}/* */function empty(){box.innerHTML="<div style=\"color:#8a8f98;font-size:13px;padding:6px 0\">No NFL slate yet - Wooder Ice anytime TD picks land here Sundays.</div>";}function rpAml(c){var q=c/100;if(q<=0||q>=1)return"";return q>=0.5?String(Math.round(-100*q/(1-q))):"+"+String(Math.round(100*(1-q)/q));}function rpHM(ms){try{return new Date(ms).toLocaleString("en-US",{timeZone:"America/Los_Angeles",hour:"numeric",minute:"2-digit"}).toLowerCase().replace(/\s/g,"");}catch(e){return"";}}/* */var RP_CD=null;function cdFrom(j){var ts=[];(j.games||[]).forEach(function(g){var t=Date.parse(g.commence||"");if(!isNaN(t))ts.push(t);});RP_CD=ts.length?Math.min.apply(Math,ts):null;cdPaint();}function cdPaint(){var el=document.getElementById("rpNflCd");if(!el)return;if(!RP_CD){el.innerHTML="";return;}var now=Date.now();if(now>=RP_CD){el.innerHTML="<span style=\"display:inline-block;width:7px;height:7px;border-radius:50%;background:#0b6e5f;margin-right:6px;vertical-align:1px\"></span><b style=\"color:#0b6e5f\">Games underway</b><span style=\"color:#8a8f98\"> &middot; tracking live</span>";return;}var s=Math.max(0,Math.floor((RP_CD-now)/1000));var hh=Math.floor(s/3600),mm=Math.floor((s%3600)/60),ss=s%60;el.innerHTML="<span style=\"color:#b07708\">First kickoff <b>"+esc(rpHM(RP_CD))+" PT</b> in <b>"+(hh?hh+"h ":"")+mm+"m "+("0"+ss).slice(-2)+"s</b></span>";}function rpLegPx(o){var hasA=(o.odds!==undefined&&o.odds!==null&&String(o.odds)!=="");var hasC=(typeof o.price_c==="number"&&o.price_c>=1&&o.price_c<=99&&o.price_type==="contract_cents");if(hasA===hasC)return null;if(hasC)return{label:"DKP "+rpAml(o.price_c),head:rpAml(o.price_c)};return{label:"DK "+o.odds,head:String(o.odds)};}function render(j){var singles=((j.dk||{}).singles)||[],parlays=((j.dk||{}).parlays)||[];var kal=j.kalshi||{},top=kal.top10||[],bb=kal.bankroll_builder;if(!singles.length&&!parlays.length&&!top.length&&!(bb&&(bb.picks||[]).length)){empty();return;}var hd=document.getElementById("rpNflHead");if(hd){var WM={"sun-early":"EARLY PICKS","sun-afternoon":"AFTERNOON PICKS","sun-night":"NIGHT PICKS","mon-night":"MONDAY NIGHT PICKS","thu-night":"THURSDAY NIGHT PICKS"};var wt=WM[j.window]||((typeof j.window==="string"&&j.window)?(j.window.replace(/-/g," ").toUpperCase()+" PICKS"):"");hd.innerHTML=wt?("<div style=\"font-size:20px;font-weight:800;letter-spacing:.05em;margin:0 0 1px\">"+esc(wt)+"</div><div id=\"rpNflCd\" style=\"font-size:13px;margin:0 0 6px;min-height:16px\"></div>"):"";}var h="<div style=\"font-size:12px;color:#8a8f98;margin:2px 0 4px\">"+esc(j.window_label||"")+(j.generated_at?" &middot; posted "+esc(ptLabel(j.generated_at)):"")+"</div>";if(singles.length){h+="<div class=\"sect\" style=\"margin-top:10px\">DraftKings singles</div>";singles.forEach(function(s,i){var kl=null;top.forEach(function(t){if((t.player||"").toLowerCase()===(s.player||"").toLowerCase()&&(t.matchup||"")===(s.matchup||""))kl=t;});var px=rpLegPx(s);if(!px)return;var chips=chip("DKP",px.label,okUrl(s.link),null);var kc=RPCHIPS[RPKEY(s.player,s.team)];RP_CARDED_TM=j.generated_at?rpHM(Date.parse(j.generated_at)):"";var ctm=RP_CARDED_TM;if(kc&&ctm)chips+=chip("KAL","KAL "+rpAml(kc.ask_c)+" \u00b7 "+ctm,okUrl(kc.url),null);else if(kl&&ctm)chips+=chip("KAL","KAL "+rpAml(kl.price_c)+" \u00b7 "+ctm,okUrl(kl.link),null);h+="<div class=\"rpnpick\"><div class=\"pick-head\"><span class=\"gamelink\" style=\"cursor:default\"><span class=\"num\">"+(i+1)+".</span><span class=\"name\"><b>"+esc(s.player)+"</b> anytime TD</span></span><span class=\"uo\"><span class=\"odds\">"+esc(px.head)+"</span></span></div>"+"<div class=\"sub\">"+esc(s.matchup||"")+"</div><div class=\"sub rpntrk\" data-trk=\""+esc(RPKEY(s.player,s.team))+"\" style=\"margin-top:3px;font-size:12px\"></div>"+(chips?"<div class=\"chips\">"+chips+"</div>":"")+"</div>";});}if(parlays.length){h+="<div class=\"rpwhead\" style=\"margin-top:18px\">Parlays</div>";parlays.forEach(function(p){var _bad=false;var legs=(p.legs||[]).map(function(l){var lp=rpLegPx(l);if(!lp)_bad=true;return esc(l.player)+" ("+(lp?esc(lp.head):"?")+")";}).join(" + ");if(_bad)return;var _co=p.combined_odds,_cc=p.combined_price_c,_hasCO=(_co!==undefined&&_co!==null&&String(_co)!==""),_hasCC=(typeof _cc==="number"&&_cc>=1&&_cc<=99&&p.price_type==="contract_cents");if(_hasCO===_hasCC)return;var _clab=_hasCC?("DKP "+rpAml(_cc)):("DK "+_co),_chead=_hasCC?rpAml(_cc):String(_co);var chips=chip("DKP",_clab,okUrl(p.link),okUrl(p.pm));h+="<div class=\"rpnpick\"><div class=\"pick-head\"><span class=\"gamelink\" style=\"cursor:default\"><span class=\"name\"><b>"+(p.legs||[]).length+"-leg parlay</b></span></span><span class=\"uo\"><span class=\"odds\">"+esc(_chead)+"</span></span></div>"+"<div class=\"sub\">"+legs+"</div>"+(p.est_payout?"<div class=\"sub\">Est. payout "+esc(p.est_payout)+"</div>":"")+(chips?"<div class=\"chips\">"+chips+"</div>":"")+"</div>";});}if(top.length){h+="<div class=\"sect\" style=\"margin-top:14px\">Kalshi top "+top.length+"</div>";top.forEach(function(t,i){h+="<div class=\"rpnpick\"><div class=\"pick-head\"><span class=\"gamelink\" style=\"cursor:default\"><span class=\"num\">"+(i+1)+".</span><span class=\"name\"><b>"+esc(t.player)+"</b></span></span><span class=\"uo\"><span class=\"odds\">"+esc(rpAml(t.price_c))+"</span></span></div>"+"<div class=\"sub\">"+esc(t.matchup||"")+" &middot; "+Math.round((t.prob||0)*100)+"%</div>"+"<div class=\"chips\">"+chip("KAL","KAL "+rpAml(t.price_c),okUrl(t.link),null)+"</div></div>";});}if(bb&&(bb.picks||[]).length){h+="<div class=\"rpwhead\" style=\"margin-top:18px\">Bankroll Builder</div>";var bchips="";(bb.picks||[]).forEach(function(b2){bchips+=chip("KAL","KAL "+rpAml(b2.price_c),okUrl(b2.link),null);});h+="<div class=\"rpnpick\"><div class=\"pick-head\"><span class=\"gamelink\" style=\"cursor:default\"><span class=\"name\"><b>"+esc(bb.matchup||"")+"</b></span></span></div>"+"<div class=\"sub\">"+(bb.picks||[]).map(function(b2){return esc(b2.player)+" "+esc(rpAml(b2.price_c));}).join(" + ")+"</div>"+(bb.est_cost_c?"<div class=\"sub\">Sum of individual asks "+esc(bb.est_cost_c)+"c &middot; not a combined quote</div>":"")+(bchips?"<div class=\"chips\">"+bchips+"</div>":"")+"</div>";}box.innerHTML=h;try{window.rpLg.markKind(box.parentNode,j.kind);}catch(e){}try{if(window.rpFilter)rpFilter(localStorage.getItem("rp_state"));}catch(e){}}fetch("slates/nfl_chips.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){return r.ok?r.json():null;}).then(function(cj){/* */((cj&&cj.legs)||[]).forEach(function(l){if(l.kalshi&&typeof l.kalshi.ask_c==="number")RPCHIPS[RPKEY(l.player,l.team)]={ask_c:l.kalshi.ask_c,url:l.kalshi.url,ticker:(typeof l.kalshi.ticker==="string"?l.kalshi.ticker:null)};});}).catch(function(){}).then(function(){fetch("slates/nfl_latest.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){if(!j||j.version!==1){empty();return;}try{if(j.generated_at&&Date.now()-Date.parse(j.generated_at)>4*24*3600*1000){empty();return;}}catch(e){}render(j);updTrk();updChips();setInterval(function(){updTrk();updChips();},60000);setInterval(cdPaint,1000);}).catch(empty);});})();</script><div class="rpsec" style="border:1px dashed rgba(127,127,127,.35);border-radius:12px;padding:11px 12px;margin-top:14px"><div id="rpNightHead"></div><div class="rpwhead">Anytime TD Scorers - Night</div><div id="rpNight"><div style="color:#8a8f98;font-size:13px;padding:6px 0">Loading&hellip;</div></div></div><script>(function(){var box=document.getElementById("rpNight");if(!box)return;function esc(s){var M={"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"};return String(s==null?"":s).replace(/[&<>"]/g,function(c){return M[c];});}function okUrl(u){return (typeof u==="string"&&u.indexOf("https://")===0)?u:null;}function rpAml(c){var q=c/100;if(q<=0||q>=1)return"";return q>=0.5?String(Math.round(-100*q/(1-q))):"+"+String(Math.round(100*(1-q)/q));}function rpHM(ms){try{return new Date(ms).toLocaleString("en-US",{timeZone:"America/Los_Angeles",hour:"numeric",minute:"2-digit"}).toLowerCase().replace(/\s/g,"");}catch(e){return"";}}function ptLabel(iso){try{return new Date(iso).toLocaleString("en-US",{timeZone:"America/Los_Angeles",weekday:"short",hour:"numeric",minute:"2-digit"})+" PT";}catch(e){return"";}}function chip(bk,label,url){if(!url)return "";return '<span class="chip rpnontap" data-bk="'+bk+'" data-book="'+bk+'" data-sb="'+esc(url)+'">'+esc(label)+"</span>";}function RPKEY(p2,t2){return((p2||"")+"|"+(t2||"")).toLowerCase();}var RP_KO=null;function cdPaint(){var el=document.getElementById("rpNightCd");if(!el)return;if(!RP_KO){el.innerHTML="";return;}var now=Date.now();if(now>=RP_KO){el.innerHTML="";return;}var s=Math.max(0,Math.floor((RP_KO-now)/1000));var hh=Math.floor(s/3600),mm=Math.floor((s%3600)/60),ss=s%60;el.innerHTML='<span style="color:#b07708">Kickoff <b>'+esc(rpHM(RP_KO))+' PT</b> in <b>'+(hh?hh+"h ":"")+mm+"m "+("0"+ss).slice(-2)+"s</b></span>";}function render(j){var singles=((j.dk||{}).singles)||[];var gl=((j.kalshi||{}).game_lines)||[];var sgp=j.sgp_idea||null;if(!singles.length&&!gl.length&&!sgp){box.innerHTML='<div style="color:#8a8f98;font-size:13px;padding:6px 0">No night slate yet.</div>';return;}var hd=document.getElementById("rpNightHead");if(hd){hd.innerHTML='<div style="font-size:20px;font-weight:800;letter-spacing:.05em;margin:0 0 1px">NIGHT PICKS</div><div id="rpNightCd" style="font-size:13px;margin:0 0 6px;min-height:16px"></div>';}RP_KO=j.kickoff?Date.parse(j.kickoff):null;cdPaint();setInterval(cdPaint,1000);var h='<div style="font-size:12px;color:#8a8f98;margin:2px 0 4px">'+(j.kickoff?esc(ptLabel(j.kickoff)):esc(j.window_label||""))+(j.generated_at?" &middot; posted "+esc(ptLabel(j.generated_at)):"")+"</div>";if(singles.length){var sao=j.generated_at?rpHM(Date.parse(j.generated_at)):"";h+='<div class="sect" style="margin-top:10px">DraftKings singles'+(sao?" &middot; as of "+esc(sao)+" PT":"")+"</div>";singles.forEach(function(s,i){var pc=(typeof s.price_c==="number"&&s.price_c>=1&&s.price_c<=99&&s.price_type==="contract_cents")?s.price_c:null;if(pc===null)return;var chips=chip("DKP","DKP "+rpAml(pc),okUrl(s.link));h+='<div class="rpnpick"><div class="pick-head"><span class="gamelink" style="cursor:default"><span class="num">'+(i+1)+'.</span><span class="name"><b>'+esc(s.player)+'</b> anytime TD</span></span><span class="uo"><span class="odds">'+esc(rpAml(pc))+'</span></span></div>'+'<div class="sub">'+esc(s.matchup||"")+'</div><div class="sub rpntrk" data-trk="'+esc(RPKEY(s.player,s.team))+'" style="margin-top:3px;font-size:12px"></div>'+(chips?'<div class="chips">'+chips+"</div>":"")+"</div>";});}if(sgp&&(sgp.legs||[]).length){var names=sgp.legs.map(function(l){return esc(l.player);}).join(" + ");var ev=okUrl((singles[0]||{}).link);var sc=chip("DKP","DKP",ev);h+='<div class="rpnpick"><div class="pick-head"><span class="gamelink" style="cursor:default"><span class="name"><b>'+esc(sgp.title||"Same Game Parlay idea")+'</b></span></span></div>'+'<div class="sub">'+names+" "+esc(sgp.market||"")+"</div>"+(sgp.note?'<div class="sub">'+esc(sgp.note)+"</div>":"")+(sc?'<div class="chips">'+sc+"</div>":"")+"</div>";}if(gl.length){var cap=gl[0].captured_at?rpHM(Date.parse(gl[0].captured_at)):"";h+='<div class="sect" style="margin-top:14px">Kalshi game lines'+(cap?" &middot; as of "+esc(cap)+" PT":"")+"</div>";gl.forEach(function(g){var pc=(typeof g.price_c==="number"&&g.price_c>=1&&g.price_c<=99)?g.price_c:null;if(pc===null)return;var kc=chip("KAL","KAL "+rpAml(pc)+(cap?" · "+cap:""),okUrl(g.link));h+='<div class="rpnpick"><div class="pick-head"><span class="gamelink" style="cursor:default"><span class="name"><b>'+esc(g.title)+'</b></span></span><span class="uo"><span class="odds">'+esc(rpAml(pc))+'</span></span></div>'+'<div class="sub">'+esc(g.market||"")+" &middot; LAR @ DEN</div>"+(kc?'<div class="chips">'+kc+"</div>":"")+"</div>";});}box.innerHTML=h;try{window.rpLg.markKind(box.parentNode,j.kind);}catch(e){}try{if(window.rpFilter)rpFilter(localStorage.getItem("rp_state"));}catch(e){}}fetch("slates/nfl_night.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){if(!j||j.version!==1||j.window!=="sun-night")return;render(j);}).catch(function(){});})();</script><div class="rpsec" style="margin-top:14px;border:1px solid rgba(11,110,95,.45);border-radius:12px;padding:11px 12px" id="rpNightSgpCard" hidden><div class="rpwhead" style="margin-top:0">Night eight-leg DK idea</div><div id="rpNightSgp"></div></div><script>(function(){var box=document.getElementById("rpNightSgp"),card=document.getElementById("rpNightSgpCard");if(!box||!card)return;function esc(s){return String(s==null?"":s).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"}[c]||"&quot;";});}function american(n){if(typeof n!=="number"||n<=0||n>=100)return "";return n<50?"+"+Math.round(100*(100-n)/n):String(Math.round(-100*n/(100-n)));}function stamp(s){try{return new Date(s).toLocaleString("en-US",{timeZone:"America/Los_Angeles",hour:"numeric",minute:"2-digit"}).toLowerCase().replace(/\s/g,"")+" PT";}catch(e){return "";}}fetch("slates/nfl_night_sgp.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){if(!j||j.version!==1||j.kind!=="nfl-sgp-idea"||j.status!=="idea_only"||j.combined_price!==null||!Array.isArray(j.legs)||j.legs.length!==8||j.matchup!=="LAR @ DEN")return;var rows=j.legs.map(function(l,i){var a=american(l.price_c);if(!a||!l.player||!l.market||!l.captured_at||l.price_type!=="displayed_probability_percent")return "";return "<div class=\"rpnpick\" style=\"padding:8px 0\"><div style=\"display:flex;justify-content:space-between;gap:12px;align-items:baseline\"><span style=\"font-size:13px\">"+(i+1)+". <b>"+esc(l.player)+"</b> "+esc(l.market)+"</span><b style=\"white-space:nowrap\">"+a+"</b></div><div style=\"font-size:11px;color:#8a8f98;margin-top:2px\">DK Predictions · as of "+esc(stamp(l.captured_at))+(typeof l.source_snapshot_c==="number"&&l.source_snapshot_c!==l.price_c?" · Wooder Ice\u2019s snapshot "+l.source_snapshot_c+"c; live DK "+l.price_c+"% at capture":"")+" · selection link unavailable</div></div>";});if(rows.some(function(x){return !x;}))return;box.innerHTML="<div style=\"font-size:12px;color:#8a8f98;margin:3px 0 8px\">LAR @ DEN · Sunday 5:20pm PT · idea only, not bought</div>"+rows.join("")+"<div style=\"font-size:12px;color:#8a8f98;margin-top:9px;line-height:1.45\">Individual DK displayed percentages converted to American-style equivalents at capture. Prices can move. No combined DK quote or wager posted. Event page is not an exact-selection link, so these rows are unlinked.</div>";card.hidden=false;try{window.rpLg.markKind(card,j.kind);}catch(e){}}).catch(function(){});})();</script><div class="rpsec" style="margin-top:14px;border:1px solid rgba(11,110,95,.45);border-radius:12px;padding:11px 12px"><div class="rpwhead" style="margin-top:0">FIRST TD SCORERS</div><div id="rpFtd" class="rpbox"></div></div><script>(function(){var box=document.getElementById("rpFtd");if(!box)return;function G(f,a,b){try{return window.rpLg[f](a,b);}catch(e){return null;}}function esc(s){var M={"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"};return String(s==null?"":s).replace(/[&<>"]/g,function(c){return M[c];});}function ptT(iso){try{return new Date(iso).toLocaleString("en-US",{timeZone:"America/Los_Angeles",hour:"numeric",minute:"2-digit"})+" PT";}catch(e){return "";}}fetch("slates/wooder_first_td.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){var ps=(j&&j.picks)||[];if(!ps.length){box.parentNode.style.display="none";return;}box.innerHTML=ps.map(function(p,i){if(!p||!p.player||!p.market||!p.american)return "";return "<div"+(G("attr",p)||"")+" style=\"margin-top:8px;border:1px solid rgba(11,110,95,.35);border-radius:10px;padding:9px 11px\">"+"<div style=\"font-size:10px;font-weight:700;letter-spacing:.09em;color:#0a7c5c\">PERSONAL PICK "+(i+1)+"</div>"+"<div style=\"display:flex;justify-content:space-between;align-items:baseline;margin-top:3px\"><b>"+esc(p.player)+"</b><span style=\"font-weight:700\">"+esc(p.american)+"</span></div>"+"<div style=\"font-size:12px;color:#8a8f98;margin-top:2px\">"+esc(p.market)+" &middot; "+esc(p.matchup||"")+(p.commence?" &middot; "+esc(ptT(p.commence)):"")+"</div>"+"</div>";}).join("");}).catch(function(){box.parentNode.style.display="none";});})();</script></section><details id="how" class="card wi-verify rpkeep"><summary>How we verify <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg></summary><div id="rpWNote" class="rpkeep"><ul><li><strong>Placed</strong> means Wooder Ice reported the ticket. Stake, fill and settlement aren't independently verified.</li><li><strong>Won / met</strong> means the official ESPN final cleared the line and the Kalshi contract settled YES. It isn't a verified payout.</li><li>Prices are reference snapshots converted from Kalshi cents, not live quotes. Combined parlay odds are left out rather than guessed.</li><li>Wooder Ice picks are separate from the RixPicks card and record. RixPicks places no wagers.</li></ul></div></details>"""
+r"""<section class="rpsec wi-section" data-filter="record" aria-label="Rolling record" hidden><div id="rpWRecWrap" style="margin-top:14px;border:1px solid rgba(127,127,127,.35);border-radius:12px;padding:11px 12px"><div id="rpWRecHead" style="display:flex;justify-content:space-between;align-items:center;cursor:pointer;user-select:none"><div class="rpwhead">Rolling Record</div><span id="rpWRecChev" style="font-size:14px;font-weight:700;color:#8a8f98;padding:0 4px;line-height:1">v</span></div><div id="rpWRecBody" style="display:none"><div style="font-size:12px;color:#8a8f98;margin:2px 0 8px">Wooder Ice picks only - separate from the RixPicks card and record.</div><div id="rpWRec"><div style="color:#8a8f98;font-size:13px;padding:6px 0">Loading&hellip;</div></div></div></div><script>(function(){var box=document.getElementById("rpWRec");if(!box)return;var head=document.getElementById("rpWRecHead");if(head)head.onclick=function(){var b=document.getElementById("rpWRecBody");var c=document.getElementById("rpWRecChev");if(!b||!c)return;var open=b.style.display!=="none";b.style.display=open?"none":"";c.textContent=open?"v":"^";};function esc(s){var M={"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"};return String(s==null?"":s).replace(/[&<>"]/g,function(c){return M[c];});}var MM={anytime_td:"Anytime TD",home_run:"Home Run",ml:"ML",passing_yards:"Passing Yds",pass_td:"Pass TD",receptions:"Receptions",rushing_yards:"Rush Yds",total_over:"Total Over",first_td:"First TD"};function wlabel(w){return String(w||"").replace(/-\d{4}-\d{2}-\d{2}$/,"").replace(/-/g," ").replace(/\b\w/g,function(c){return c.toUpperCase();});}function pill(st){var m={w:["#0b6e5f","W"],won:["#0b6e5f","W"],l:["#e5484d","L"],lost:["#e5484d","L"],p:["#8a8f98","P"],push:["#8a8f98","P"],"void":["#8a8f98","Void"]};var x=m[String(st||"").toLowerCase()];if(!x)return "<span style=\"color:#8a8f98;font-size:11px;font-weight:700\">pending</span>";return "<span style=\"color:"+x[0]+";font-size:11px;font-weight:700\">"+x[1]+"</span>";}function thru(j){var t=String(j.through||"").slice(0,10);if(!t)(j.picks||[]).forEach(function(p){var d=String(p.received||"").slice(0,10);if(/^\d{4}-\d{2}-\d{2}$/.test(d)&&d>t)t=d;});if(!/^\d{4}-\d{2}-\d{2}$/.test(t))return "";try{return new Date(t+"T12:00:00Z").toLocaleDateString("en-US",{timeZone:"UTC",weekday:"short",month:"short",day:"numeric"});}catch(e){return t;}}function paint(j){var r=j.record||{};var h="<div style=\"font-size:17px;font-weight:800\">"+(r.wins||0)+"-"+(r.losses||0)+((r.pushes||0)?("-"+r.pushes):"")+" <span style=\"font-size:12px;font-weight:600;color:#8a8f98\">"+(r.pending||0)+" pending</span></div>";var tl=thru(j);if(tl)h+="<div id=\"rpWRecThru\" style=\"font-size:11px;color:#8a8f98;margin:1px 0 2px\">Covers picks through "+esc(tl)+"</div>";var bw=j.by_window||{};var keys=Object.keys(bw);if(keys.length){h+="<div style=\"margin:4px 0 6px\">"+keys.map(function(k){var v=bw[k]||{};return "<span style=\"display:inline-block;background:rgba(127,127,127,.12);border-radius:8px;font-size:11px;font-weight:600;padding:2px 8px;margin:2px 4px 2px 0\">"+esc(wlabel(k))+" "+(v.wins||0)+"-"+(v.losses||0)+((v.pushes||0)?("-"+v.pushes):"")+" &middot; "+(v.pending||0)+" pend</span>";}).join("")+"</div>";}var ps=j.picks||[];var byW={};var ord=[];ps.forEach(function(p){var w=p.window||"other";if(!byW[w]){byW[w]=[];ord.push(w);}byW[w].push(p);});h+=ord.map(function(w){var rows=byW[w].map(function(p){var pr=(p.price!=null?String(p.price).replace(/\/(None|null|undefined|NaN)$/,""):"");if(/^(None|null|undefined|NaN)$/.test(pr))pr="";var vn=p.venue?esc(p.venue):"";return "<div style=\"display:flex;justify-content:space-between;align-items:baseline;font-size:13px;margin-top:4px\"><span><b>"+esc(p.label||"")+"</b> <span style=\"color:#8a8f98\">"+esc(MM[p.market]||p.market||"")+(p.line!=null?(" "+esc(p.line)):"")+(p.matchup?" &middot; "+esc(p.matchup):"")+"</span></span><span style=\"white-space:nowrap\">"+(vn?("<span style=\"color:#8a8f98;font-size:11px\">"+vn+(pr?" "+esc(pr):"")+"</span> "):"")+pill(p.status)+"</span></div>";}).join("");return "<div style=\"margin-top:10px;border-top:1px solid #e4e2de;padding-top:8px\"><div style=\"font-size:11px;font-weight:700;letter-spacing:.09em;text-transform:uppercase;color:#8a8f98\">"+esc(wlabel(w))+"</div>"+rows+"</div>";}).join("");box.innerHTML=h;}function load(){fetch("slates/wooder_record.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){if(!j||!j.record||!Array.isArray(j.picks))throw 0;paint(j);}).catch(function(){var w=document.getElementById("rpWRecWrap");if(w)w.style.display="none";});}load();setInterval(load,60000);})();</script></section><script>(function(){var root=document.getElementById("st-wooder");if(!root)return;var chips=root.querySelectorAll(".wi-chips .chip"),sections=root.querySelectorAll("[data-filter]");function q(s){return root.querySelectorAll(s).length;}function mv(id){var e=document.getElementById(id);return !!(e&&e.parentNode&&e.parentNode.style.display!=="none"&&!e.parentNode.hidden);}function setChip(k,label,n){for(var i=0;i<chips.length;i++){if(chips[i].getAttribute("data-chip")===k){var s=label+(n?(" · "+n):"");if(chips[i].textContent!==s)chips[i].textContent=s;}}}function gate(){var te=document.getElementById("wiTdEmpty");if(te){var tv=!!root.querySelector("#rpNfl .rpnpick,#rpNight .rpnpick,#rpNightSgp .rpnpick,#rpFtd .rpnpick");if(te.hidden!==tv)te.hidden=tv;}var de=document.getElementById("wiDingEmpty"),dg=document.getElementById("st-ding");if(de){var dv=!!(dg&&dg.querySelector(".rpnpick"));if(de.hidden!==dv)de.hidden=dv;}}var cur="all";function hasCur(){if(q("#rpTix > .rpnpick"))return true;if(root.querySelector("#rpNfl .rpnpick,#rpNight .rpnpick,#rpNightSgp .rpnpick,#rpFtd .rpnpick,#rpBatchIdeas .rpnpick"))return true;var dg=document.getElementById("st-ding");return !!(dg&&dg.querySelector(".rpnpick"));}function apply(f){cur=f;for(var i=0;i<chips.length;i++){var av=chips[i].getAttribute("data-chip")===f?"true":"false";if(chips[i].getAttribute("aria-selected")!==av)chips[i].setAttribute("aria-selected",av);}var hc=hasCur();for(var j=0;j<sections.length;j++){var g=sections[j].getAttribute("data-filter");var hv=(f==="all")?((g==="record")||(g==="winners"&&hc)):(g!==f);if(sections[j].hidden!==hv)sections[j].hidden=hv;}var wt=document.getElementById("rpxWooTix");if(wt){var wd=(f==="all"||f==="live")?"":"none";if(wt.style.display!==wd)wt.style.display=wd;}gate();}function refresh(){setChip("live","Live",q("#rpTix > .rpnpick"));setChip("winners","Winners",q("#rpWinBox > .slip"));setChip("futures","Futures ideas",q("#rpCmbFut .wi-future"));apply(cur);}for(var i=0;i<chips.length;i++)chips[i].addEventListener("click",function(){apply(this.getAttribute("data-chip"));});if(window.MutationObserver){var obs=function(){mo.observe(root,{childList:true,subtree:true,attributes:true,attributeFilter:["style","hidden"]});var d1=document.getElementById("st-ding");if(d1)mo.observe(d1,{childList:true,subtree:true});};var mo=new MutationObserver(function(){mo.disconnect();refresh();obs();});obs();}apply("all");refresh();})();</script>"""
)

# Wooder WNBA three-leg idea; separate from the NFL night idea and tickets.
# Research snapshots remain marked as such when the source cannot be live rechecked.
# PLACEMENT (9/27 4:34 PT via main, standing): his WNBA content always lives on the WNBA tab, never the Wooder tab.
wnba_entry=(
r'<div style="margin-top:14px;border:1px solid rgba(11,110,95,.45);border-radius:12px;padding:11px 12px" id="rpWnbaSgpCard" hidden>'
r'<div class="rpwhead" style="margin-top:0">WNBA three-leg SGP idea</div><div id="rpWnbaSgp"></div></div>'
r'<script>(function(){'
r'var box=document.getElementById("rpWnbaSgp"),card=document.getElementById("rpWnbaSgpCard");if(!box||!card)return;'
r'function esc(s){return String(s==null?"":s).replace(/[&<>"]/g,function(c){return c==="&"?"&amp;":c==="<"?"&lt;":c===">"?"&gt;":"&quot;";});}'
r'function aml(n){return typeof n!=="number"||n<=0||n>=100?"":(n<50?"+"+Math.round(100*(100-n)/n):String(Math.round(-100*n/(100-n))));}'
r'function stamp(s){try{return new Date(s).toLocaleString("en-US",{timeZone:"America/Los_Angeles",hour:"numeric",minute:"2-digit"}).toLowerCase().replace(/\s/g,"")+" PT";}catch(e){return "";}}'
r'fetch("slates/wnba_sgp_idea.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){'
r'if(!j||j.version!==1||j.kind!=="wnba-sgp-idea"||j.status!=="idea_only"||j.combined_price!==null||!Array.isArray(j.legs)||j.legs.length!==3)return;'
r'var rows=j.legs.map(function(l,i){var d=aml(l.dk_display_probability);if(!l.player||!l.original_market||!l.dk_market||!d)return "";var sub=l.original_market!==l.dk_market?"<div style=\"font-size:11px;color:#b07708\">DK substitute: "+esc(l.dk_market)+" is stricter than original "+esc(l.original_market)+"</div>":"";var kal=l.kalshi_status==="not_verified"?"Kalshi: exact selection unavailable / no quote verified":("Kalshi "+esc(l.kalshi_market)+" "+aml(l.kalshi_display_probability)+(l.kalshi_status==="stricter_substitute"?" (stricter than original "+esc(l.original_market)+")":"")+" · as of "+esc(stamp(l.kalshi_as_of))+" · "+(l.kalshi_verified==="web_page_snapshot"?"board snapshot":"research snapshot, not live-verified")+", no exact link");return "<div class=\"rpnpick\" style=\"padding:8px 0\"><div style=\"display:flex;justify-content:space-between;gap:12px;align-items:baseline\"><span style=\"font-size:13px\">"+(i+1)+". <b>"+esc(l.player)+"</b> "+esc(l.original_market)+"</span><b style=\"white-space:nowrap\">"+d+"</b></div>"+sub+"<div style=\"font-size:11px;color:#8a8f98;margin-top:2px\">DK "+esc(l.dk_market)+" · as of "+esc(stamp(l.dk_as_of))+" · research snapshot, not live-verified · no exact link</div><div style=\"font-size:11px;color:#8a8f98;margin-top:2px\">"+kal+"</div></div>";});'
r'if(rows.some(function(x){return !x;}))return;box.innerHTML="<div style=\"font-size:12px;color:#8a8f98;margin:3px 0 8px\">WAS @ ATL · Sunday 4:00pm PT · idea only, not bought</div>"+rows.join("")+"<div style=\"font-size:12px;color:#8a8f98;margin-top:9px;line-height:1.45\">Individual displayed probabilities converted to American-style equivalents; not executable quotes. Kalshi has no complete three-leg match. No combined quote or wager posted. All rows unlinked without exact-selection links.</div>";card.hidden=false;}).catch(function(){});})();</script>')


# (The WNBA panel's own copy of the Wooder tickets box, rpTixW, is gone: the one ticket box on the Wooder tab
# shows the WNBA ticket in the WNBA tab as well, Oct 7.)

fut_watch_html=''
if FUT:
    try:
        import urllib.request as _u, datetime as _dt
        from zoneinfo import ZoneInfo as _ZI
        _today=_dt.datetime.now(_ZI('America/Los_Angeles')).strftime('%Y%m%d')
        _REG=json.load(open(os.path.join(os.path.dirname(__file__),'..','config_leagues.json')))['leagues']
        _LGMAP={k:(v['espn'],v.get('logo_dir')) for k,v in _REG.items() if v.get('espn') and v.get('futures')}
        _held={}
        for _f in FUT:
            if _f.get('settlement'): continue  # settled ticket: never a live-today card
            if _f.get('league') not in _LGMAP or not _f.get('abbr'): continue
            _held.setdefault(_f['team'],{'abbr':_f['abbr'],'mkts':[],'lg':_f['league']})
            _lbl='SB' if 'Super Bowl' in _f['market'] else (_f['market'][:-9] if _f['market'].endswith(' Champion') else _f['market'])
            if _lbl not in _held[_f['team']]['mkts']: _held[_f['team']]['mkts'].append(_lbl)
        _sbs={}
        for _lg in {v['lg'] for v in _held.values()}:
            try:
                _prm='&'+_REG[_lg].get('espn_params','') if _REG[_lg].get('espn_params') else ''
                _req=_u.Request('https://site.api.espn.com/apis/site/v2/sports/%s/scoreboard?dates='%_LGMAP[_lg][0]+_today+'&limit=100'+_prm,headers={'User-Agent':'python-urllib/3.10'})
                _sbs[_lg]=json.load(_u.urlopen(_req,timeout=15))
            except Exception: pass
        _mlogo={}
        for _lg2,_sb2 in _sbs.items():
            for _ev2 in _sb2.get('events',[]):
                for _c2 in (_ev2.get('competitions') or [{}])[0].get('competitors',[]):
                    _t2=_c2.get('team') or {}
                    if _t2.get('logo'): _mlogo[(_lg2,_t2.get('displayName',''))]=_t2['logo']
        _fw=[];_fwgot=set()
        for _lg,_sb in _sbs.items():
          for ev in _sb.get('events',[]):
            _est=(ev.get('status') or {}).get('type') or {}
            if _est.get('state')=='post' or _est.get('completed'): continue  # audit finding 3: a FINAL game is never a LIVE TODAY futures card
            cs=ev['competitions'][0]['competitors']
            aw=next((c for c in cs if c['homeAway']=='away'),None); hm=next((c for c in cs if c['homeAway']=='home'),None)
            if not aw or not hm: continue
            an=aw['team']['displayName']; hn=hm['team']['displayName']
            for t,info in _held.items():
                if (t==an or t==hn) and info['lg']==_lg:
                    _side='away' if t==an else 'home'
                    _isrc=_mlogo.get((_lg,t)) or ('https://a.espncdn.com/i/teamlogos/%s/500/%s.png'%(_LGMAP[_lg][1],info['abbr']) if _LGMAP[_lg][1] else '')
                    _fimg='<img src="%s" style="width:20px;height:20px;vertical-align:-4px;margin-right:7px" onerror="this.remove()">'%_isrc if _isrc else ''
                    _fw.append('<a href="%s" style="text-decoration:none;color:inherit"><div class="pick" data-espn="%s" data-eid="%s" data-away="%s" data-home="%s" data-side="%s"><div class="pick-head"><span class="name">%s<b>%s</b></span><span class="futpill">LIVE TODAY</span></div><div class="sub">futures: %s <span class="ls" data-ls></span></div></div></a>'%('live.html?espn='+_LGMAP[_lg][0].replace('/','%2F')+'&eid='+str(ev['id']) if _LGMAP[_lg][0] in {'football/nfl','football/college-football','basketball/nba','basketball/wnba','basketball/mens-college-basketball','basketball/womens-college-basketball','baseball/mlb','hockey/nhl','tennis/atp','tennis/wta','soccer/usa.1','soccer/usa.nwsl','golf/pga','racing/nascar-premier','mma/ufc'} and str(ev['id']).isdecimal() else 'futures.html?v={build_sha}',_LGMAP[_lg][0],ev['id'],html.escape(an),html.escape(hn),_side,_fimg,html.escape(t),' &middot; '.join(html.escape(x) for x in info['mkts'])))  # 12:31 core fix: futures-live rows bind their event id - rpLsTick's strict eid lane (J-101) hydrates them with the same live score/clock/quarter data as score rows; no eid = static row was the root defect
                    _fwgot.add(t)
                    break
        _fw2=[]
        _tola=_dt.datetime.now(_ZI('America/Los_Angeles')).date().isoformat()
        for _f in FUT:
            if _f.get('settlement'): continue
            if _f.get('placed')!=_tola or _f.get('league') not in _LGMAP or not _f.get('abbr'): continue
            if _f['team'] in _fwgot: continue  # game-day card already carries them
            _fwgot.add(_f['team'])
            _isrc2='https://a.espncdn.com/i/teamlogos/%s/500/%s.png'%(_LGMAP[_f['league']][1],_f['abbr']) if _LGMAP[_f['league']][1] else ''
            _fimg2='<img src="%s" style="width:20px;height:20px;vertical-align:-4px;margin-right:7px" onerror="this.remove()">'%_isrc2 if _isrc2 else ''
            _lbl2='SB' if 'Super Bowl' in _f['market'] else (_f['market'][:-9] if _f['market'].endswith(' Champion') else _f['market'])
            _da2=(' data-espn="%s"'%_LGMAP[_f['league']][0]) if _V2 else ''
            _fw2.append('<a href="futures.html?v={build_sha}" style="text-decoration:none;color:inherit"><div class="pick"%s>%s<b>%s</b> <span style="color:#8a8f98;font-size:12px">new futures: %s &middot; %s</span></div></a>'%(_da2,_fimg2,html.escape(_f['team']),html.escape(_lbl2),html.escape(_f.get('odds',''))))
        fut_watch_html=('' if not _fw2 else '<div class="sect" style="margin-top:22px">New futures</div>'+''.join(_fw2))+('' if not _fw else '<div class="sect" style="margin-top:22px">Futures live today</div>'+''.join(_fw))
    except Exception:
        fut_watch_html=''
fut_badge_js=("try{\n"
"var rpFutSeen=JSON.parse(localStorage.getItem('rp_fut_seen')||'[]');\n"
"var rpFutIds="+json.dumps(fut_ids)+";\n"
"if(rpFutIds.some(function(i){return rpFutSeen.indexOf(i)<0;})){var nb=document.getElementById('rpFutNew');if(nb)nb.style.display='';}\n"
"}catch(e){}\n")
if man.get('parlay'):
    pl=man['parlay']
    def _leg_li(l):
        m=[p for p in man['picks'] if p['name'].lower() in l.lower() or l.lower() in p['name'].lower()]
        if not m: return f'<li>{html.escape(l)}</li>'
        p=m[0]; g=p.get('game') or {}
        inst=game_instance(g)
        if inst: l=l+' \u00b7 '+inst
        _gk3=_gpk_for(g.get('away',''),g.get('home',''),g.get('commence',''))
        if g.get('gpk'): _gk3=(str(g['gpk']),_gk3[1],_gk3[2])
        _leid=str(g.get('eid') or '')
        if not _leid and p.get('espn_league','')=='mma/ufc' and g.get('ceid'): _leid=str(g['ceid'])  # K19: combo legs bind the card event too
        _lmc=_pick_mclass(p); _lln=_pick_line(p)
        _lmattr=' data-market="%s"'%_lmc+((' data-line="%g"'%_lln) if (_lln is not None and _lmc in ('spread','total')) else '')  # same graded-verdict inputs as the pick row
        return ('<li class="cxleg" data-espn="%s" data-eid="%s" data-comp="%s" data-gpk="%s" data-aab="%s" data-hab="%s" data-away="%s" data-home="%s" data-commence="%s" data-side="%s"%s><a href="game-%s.html" style="display:block;color:inherit;text-decoration:none;margin:0 -8px;padding:2px 8px">%s<span class="ls" data-ls></span></a></li>'
                % (html.escape(p.get('espn_league','')), html.escape(_leid), html.escape(str(g.get('comp') or '')), _gk3[0], _gk3[1], _gk3[2], html.escape(g.get('away','')), html.escape(g.get('home','')), html.escape(g.get('commence','')), html.escape(p.get('side','away')), _lmattr, p['num'], html.escape(l)))
    legs=''.join(_leg_li(l) for l in pl['legs'])
    # per-platform combo chips (his 9:08 AM directive): each chip carries the platform's combo
    # price and IS the build action - no separate build button. Verified prefill routes from the
    # manifest ('routes'); where none exists, chip is price-only and taps to the platform.
    def amer_from_cents(cl):
        c=1.0
        for x in cl: c*=x
        c=c/(100**(len(cl)-1))
        if not (0<c<100): return None
        return c
    def amer_from_mls(mls):
        d=1.0
        for ml in mls: d*=(1+ml/100.0) if ml>0 else (1+100.0/abs(ml))
        if d<=1.0: return None
        return (round((d-1)*100)) if d>=2 else (-round(100/(d-1)))
    lp=[p for p in man['picks'] if any(p['name'].lower() in l.lower() or l.lower() in p['name'].lower() for l in pl['legs'])]
    nlegs=len(pl['legs'])
    routes=pl.get('routes',{})
    chips=[]
    DKPM='https://predictions.draftkings.com/'
    try:
        lgs={p.get('espn_league') for p in lp}
        if len(lgs)==1 and None not in lgs: DKPM='https://predictions.draftkings.com/en/markets/'+lgs.pop()
    except Exception: pass
    if len(lp)==nlegs:
        # Inspector ruling (Sep 26): no KAL/POLY combo chips - the exchanges have no native
        # parlay product, and per-leg chips on each pick already route to the real markets.
        # A priced chip linking to a homepage/category page is a defect; dead-combo pricing dies at the root here.
        BKML=[('DK','draftkings',None),('TSB','thescore',None),('HR','hardrockbet',None),('MGM','betmgm',None),('BR','betrivers',None)]  # FD sportsbook removed (same spec)  # DK pm: fail closed pending verified state list
        for short,pk,pm in BKML:
            mls=[]; ok=True
            for p in lp:
                side=p.get('side','away')
                if _pick_mclass(p)!='ml': ok=False; break  # moneyline prefill never prices a spread/total/prop leg
                pr=sel_books(pre.get((p['game']['away'],p['game']['home'])), p.get('game')) if p.get('game') else None
                if not pr: ok=False; break
                if pk in ('betmgm','betrivers'):
                    e=(pr.get('state_templates') or {}).get(pk) or {}
                else:
                    e=pr.get(pk) or {}
                v=e.get(f"{side}_ml")
                if v is None: ok=False; break
                mls.append(v)
            if not (ok and len(mls)==nlegs):
                # his 8:51 visibility directive: every book renders a combo chip; without full-leg
                # prices it's an unpriced inert reference, tappability still gated on verified routes.
                chips.append((short,f'<span class="chip%%BEST%% rpunpriced rpnontap"{bkstyle(short)} data-book="{short}" data-market="parlay"{_mkrec(short,"","parlay","",link="",ph=("last_pre_game" if any(_is_underway((pp.get("game") or {})) for pp in lp) else "pre_game"),lv="none",st="unknown")}>%%STAR%%{bkimg(short)}{short} \u2014</span>',None))
                continue
            r=routes.get(short) or {}
            price=r.get('price')
            if price is None: price=amer_from_mls(mls)
            if price is None:
                chips.append((short,f'<span class="chip%%BEST%% rpunpriced rpnontap"{bkstyle(short)} data-book="{short}" data-market="parlay"{_mkrec(short,"","parlay","",link="",ph=("last_pre_game" if any(_is_underway((pp.get("game") or {})) for pp in lp) else "pre_game"),lv="none",st="unknown")}>%%STAR%%{bkimg(short)}{short} \u2014</span>',None))
                continue
            # J-112 (inspector ruling, Sep 26): combined price ALWAYS renders; the chip is tappable
            # ONLY with a tap-verified executable/deepest-real destination. No verified route -> the
            # price stays and the chip is a non-tappable span under the * manual-build disclaimer.
            link=r.get('link') if r.get('verified') else None
            pmattr=f' data-pm="{pm}"' if pm else ''
            _cxph='last_pre_game' if any(_is_underway((pp.get('game') or {})) for pp in lp) else 'pre_game'
            if link:
                chips.append((short,f'<a class="chip%%BEST%%"{bkstyle(short)} href="{html.escape(link)}" data-book="{short}" data-market="parlay" data-sb="{html.escape(link)}"{pmattr}{_mkrec(short,"","parlay","",ml=price,link=link,ph=_cxph)} onclick="return rpRoute(event,this)" target="_blank" rel="noreferrer">%%STAR%%{bkimg(short)}{short} {price:+d}</a>',price))
            else:
                chips.append((short,f'<span class="chip%%BEST%% rpnontap"{bkstyle(short)} data-book="{short}" data-market="parlay"{pmattr}{_mkrec(short,"","parlay","",ml=price,link="",ph=_cxph,lv="none")}>%%STAR%%{bkimg(short)}{short} {price:+d}</span>',price))
        # combos get market chips in every state, exchanges included. No native exchange
        # parlay product exists, so the real combined price renders as an inert span (J-112), never a route.
        _kc=[]
        for p in lp:
            _v=(p.get('kalshi') or {}).get('cents')
            _pg=(p.get('game') or {})
            if _v is not None and _is_underway(_pg):
                # same-phase rule: an in-play leg contributes its pre-game snapshot, never a live quote
                _v=((SHIPPED.get(_kal_pin_key(p,_kal_explicit(p.get('kalshi')))) or {}).get('Kalshi') or {}).get('cents') or _v
            _kc.append(_v)
        if len(_kc)==nlegs and all(isinstance(x,(int,float)) and 0<x<100 for x in _kc):
            _cc=amer_from_cents(_kc)
            if _cc:
                _lab=_re_scrub.search(r'\(\s*([+-]\d+)\s*\)', pl.get('label','') or '')
                _aml=_lab.group(1) if _lab else (('+'+str(_rh((100-_cc)/_cc*100))) if _cc<50 else ('-'+str(_rh(_cc/(100-_cc)*100))))  # manifest label American is canonical (main 7:44); fallback exact, never cents
                chips.append(('KAL',f'<span class="chip%%BEST%% rpnontap"{bkstyle("KAL")} id="rpCxKAL" data-n="{nlegs}" data-book="KAL" data-market="parlay" data-cents="{_rh(_cc)}"{_mkrec("Kalshi","","parlay","",cents=_cc,link="",ph=("last_pre_game" if any(_is_underway((pp.get("game") or {})) for pp in lp) else "pre_game"),lv="none")}>%%STAR%%{bkimg("KAL")}KAL {_aml}</span>',c2ml_int(_cc)))
        _pc=[]
        for p in lp:
            _v=None
            if p.get('polymarket'):
                _pg=(p.get('game') or {})
                _psk=_ship_key(p)
                if _is_underway(_pg):
                    # same-phase rule: an in-play leg contributes its pre-game snapshot, never a live quote
                    _v=((SHIPPED.get(_psk) or {}).get('Polymarket') or {}).get('cents') or p.get('polycents')
                else:
                    try: _v=poly_price(p['polymarket']['url'],p['name'].split()[0]) or p.get('polycents')
                    except Exception: _v=p.get('polycents')
            _pc.append(_v)
        if len(_pc)==nlegs and all(isinstance(x,(int,float)) and 0<x<100 for x in _pc):
            _cp=amer_from_cents(_pc)
            if _cp:
                _aml=('+'+str(_rh((100-_cp)/_cp*100))) if _cp<50 else ('-'+str(_rh(_cp/(100-_cp)*100)))  # exact unrounded American, never cents (his all-+/- override)
                chips.append(('POLY',f'<span class="chip%%BEST%% rpnontap"{bkstyle("POLY")} id="rpCxPOLY" data-n="{nlegs}" data-book="POLY" data-market="parlay" data-cents="{_rh(_cp)}"{_mkrec("Polymarket","","parlay","",cents=_cp,link="",ph=("last_pre_game" if any(_is_underway((pp.get("game") or {})) for pp in lp) else "pre_game"),lv="none")}>%%STAR%%{bkimg("POLY")}POLY {_aml}</span>',c2ml_int(_cp)))
    order=['BR','DK','HR','KAL','MGM','POLY','TSB']  # FD sportsbook removed (same spec)  # alphabetical by chip label (his Sep 25 9:19 AM spec; matches solo order)
    chips.sort(key=lambda s: order.index(s[0]) if s[0] in order else 99)
    # best combo price gets the star left of the logo, same as solo best line (user, Sep 25 12:59 PM)
    priced=[c for c in chips if len(c)>2 and isinstance(c[2],(int,float)) and 'rppending' not in c[1]]  # audit finding 5: pending combos never take the star
    best_i=None
    if priced:  # star on the best DISPLAYED combo price - frozen prices in play included (inspector Sep 26)
        best_price=max(c[2] for c in priced)
        for i,c in enumerate(chips):
            if len(c)>2 and c[2]==best_price: best_i=i; break
    rendered=[]
    for i,c in enumerate(chips):
        h=c[1].replace('%%BEST%%',' best' if i==best_i else '').replace('%%STAR%%','\u2605 ' if i==best_i else '')
        rendered.append(h)
    pchip=f'<div class="chips" id="rpParlayChips" style="margin:10px 0">{"".join(rendered)}</div>' if chips else ''
    combo_nontap=any('rpnontap' in c[1] for c in chips)
    # his 9:10 AM carve-out: in states where combos can't legally be built, asterisk the title + one-line footnote
    parlay_html=(f'<div class="sect" id="rpParlayTitle">Parlay</div><ul class="legs">{legs}</ul><div class="note" id="rpCxLive" style="display:none;margin-top:6px"></div>{pchip}'
                 f'<div class="note" id="rpComboReg" style="display:none">* Due to regulations in your state, combos can\u2019t legally be built out for you and must be done manually.</div>'
                 f'<div class="note" id="rpParlayNote" style="display:none">{html.escape(pl.get("note",""))}</div>')

RP_STATES=[('AL','Alabama'),('AK','Alaska'),('AZ','Arizona'),('AR','Arkansas'),('CA','California'),('CO','Colorado'),('CT','Connecticut'),('DE','Delaware'),('DC','Washington D.C.'),('FL','Florida'),('GA','Georgia'),('HI','Hawaii'),('ID','Idaho'),('IL','Illinois'),('IN','Indiana'),('IA','Iowa'),('KS','Kansas'),('KY','Kentucky'),('LA','Louisiana'),('ME','Maine'),('MD','Maryland'),('MA','Massachusetts'),('MI','Michigan'),('MN','Minnesota'),('MS','Mississippi'),('MO','Missouri'),('MT','Montana'),('NE','Nebraska'),('NV','Nevada'),('NH','New Hampshire'),('NJ','New Jersey'),('NM','New Mexico'),('NY','New York'),('NC','North Carolina'),('ND','North Dakota'),('OH','Ohio'),('OK','Oklahoma'),('OR','Oregon'),('PA','Pennsylvania'),('PR','Puerto Rico'),('RI','Rhode Island'),('SC','South Carolina'),('SD','South Dakota'),('TN','Tennessee'),('TX','Texas'),('UT','Utah'),('VT','Vermont'),('VA','Virginia'),('WA','Washington'),('WV','West Virginia'),('WI','Wisconsin'),('WY','Wyoming')]
RP_FD=['AZ','AR','CO','CT','IL','IN','IA','KS','KY','LA','MD','MA','MI','MO','NJ','NY','NC','OH','PA','TN','VT','VA','WV','WY','DC','PR']
RP_DK=['AZ','AR','CO','CT','IL','IN','IA','KS','KY','LA','ME','MD','MA','MI','MO','NH','NJ','NY','NC','OH','OR','PA','TN','VT','VA','WV','WY','DC']
# U-GEO-002 core data: full 51-jurisdiction arm-level legality table (research task, as-of 2026-09-26; state-legality.json committed to RixPicksSystem). Mechanism consumes DATA - flips land as data edits, never code.
RP_LEGAL_ASOF='2026-09-26'
TABLE={"AK": ["KAL", "POLY", "DKP", "FDP"], "AL": ["KAL", "POLY", "DKP", "FDP"], "AR": ["DK", "FD", "KAL", "POLY"], "AZ": ["DK", "FD", "TSB", "HR", "MGM", "BR", "KAL"], "CA": ["KAL", "POLY", "DKP", "FDP"], "CO": ["DK", "FD", "TSB", "HR", "MGM", "BR", "KAL", "POLY"], "CT": ["DK", "FD", "KAL"], "DC": ["DK", "FD", "TSB", "MGM", "KAL", "POLY"], "DE": ["BR", "KAL", "POLY", "DKP", "FDP"], "FL": ["HR", "KAL", "POLY", "DKP", "FDP"], "GA": ["KAL", "POLY", "DKP", "FDP"], "HI": ["KAL", "POLY", "DKP", "FDP"], "IA": ["DK", "FD", "TSB", "MGM", "BR", "KAL", "POLY"], "ID": ["KAL", "POLY", "DKP", "FDP"], "IL": ["DK", "FD", "TSB", "HR", "MGM", "BR", "KAL", "POLY"], "IN": ["DK", "FD", "TSB", "HR", "MGM", "BR", "KAL", "POLY"], "KS": ["DK", "FD", "TSB", "MGM", "KAL", "POLY"], "KY": ["DK", "FD", "TSB", "MGM", "KAL", "POLY"], "LA": ["DK", "FD", "TSB", "MGM", "BR", "KAL", "POLY"], "MA": ["DK", "FD", "TSB", "MGM", "KAL", "POLY"], "MD": ["DK", "FD", "TSB", "MGM", "BR", "KAL"], "ME": ["DK", "KAL", "POLY"], "MI": ["DK", "FD", "TSB", "HR", "MGM", "BR"], "MN": ["KAL", "POLY", "DKP", "FDP"], "MO": ["DK", "FD", "TSB", "MGM", "KAL", "POLY"], "MS": ["MGM", "KAL", "POLY"], "MT": ["KAL", "POLY"], "NC": ["DK", "FD", "TSB", "MGM", "KAL", "POLY"], "ND": ["KAL", "POLY", "DKP", "FDP"], "NE": ["KAL", "POLY", "DKP", "FDP"], "NH": ["DK", "KAL", "POLY"], "NJ": ["DK", "FD", "TSB", "HR", "MGM", "BR", "KAL", "POLY"], "NM": ["KAL", "POLY", "DKP", "FDP"], "NV": ["MGM"], "NY": ["DK", "FD", "TSB", "MGM", "BR", "KAL", "POLY"], "OH": ["DK", "FD", "TSB", "HR", "MGM", "BR", "KAL", "POLY"], "OK": ["KAL", "POLY", "DKP", "FDP"], "OR": ["DK", "KAL", "POLY"], "PA": ["DK", "FD", "TSB", "MGM", "BR", "KAL", "POLY"], "RI": ["KAL", "POLY", "DKP", "FDP"], "SC": ["KAL", "POLY", "DKP", "FDP"], "SD": ["KAL", "POLY", "DKP", "FDP"], "TN": ["DK", "FD", "TSB", "HR", "MGM", "KAL"], "TX": ["KAL", "POLY", "DKP", "FDP"], "UT": ["DKP", "FDP"], "VA": ["DK", "FD", "TSB", "HR", "MGM", "BR", "KAL", "POLY"], "VT": ["DK", "FD", "KAL", "POLY"], "WA": ["POLY"], "WI": ["KAL", "POLY"], "WV": ["DK", "FD", "TSB", "MGM", "BR", "KAL", "POLY"], "WY": ["DK", "FD", "MGM", "KAL", "POLY"]}  # U-GEO-002 core data: state-legality.json (as-of 2026-09-26, RixPicksSystem); construction = status in licensed_live/limited/live/live_contested/blocked_imminent (rule 3: blocked_imminent stays SHOWN until geoblock confirms): state-legality.json (as-of 2026-09-26, RixPicksSystem) baked at build time
RP_LEGAL_STATE=TABLE
RP_LEGAL_BI_DATA={'OH':['KAL'],'TN':['KAL']}  # blocked_imminent in-data flags (shown with caveat until geoblock confirms) - from state-legality.json blocked_imminent_flag
# arms present in the table with no chip feed yet: TSB (theScore Bet - ESPN BET is DEAD, PENN terminated Nov 2025; chip + feed mapping land when a verified theScore source exists). B365/FAN not in the researched table -> fail closed (never render).
RP_MGM=['AZ','CO','DC','IL','IN','IA','KS','KY','LA','MA','MD','MI','MS','NJ','NV','NY','NC','OH','PA','TN','VA','WV','WY']
RP_B365=['AZ','CO','IL','IN','IA','KS','KY','LA','NJ','NC','OH','PA','TN','VA']
RP_FAN=['AZ','CO','CT','DC','IL','IN','IA','KS','KY','LA','MA','MD','MI','NC','NJ','NY','OH','PA','TN','VT','VA','WV','WY']
RP_TSB=['AZ','CO','DC','IL','IN','IA','KS','KY','LA','MA','MD','MI','MO','NJ','NY','NC','OH','PA','TN','VA','WV']  # theScore Bet 20 states + DC (U-GEO-003)
RP_HR=['AZ','CO','FL','IL','IN','MI','NJ','OH','TN','VA']
RP_BR=['AZ','CO','CT','DE','DC','IL','IN','IA','KS','KY','LA','ME','MD','MA','MI','NH','NJ','NY','NC','OH','OR','PA','RI','TN','VT','VA','WV','WY']

# --- shell: v2 dark redesign when RP_V2=1; otherwise the locked v1.2.0 markup, byte-for-byte.
# 9/27 (owner): the Yesterday strip is PER-LEAGUE - a tab shows only its own league's
# results, from manifest yesterday_by_league {tab_key: "3-0 - ..."}. No entry for a tab = strip
# hidden (never fabricate, never show another league's results). Legacy aggregate
# man['yesterday'] stays data-only; v2 never renders it globally.
_yestr=''
_YBL=man.get('yesterday_by_league') or {}
_cnote_html=('<div class="cardnote">'+html.escape(str(man['card_note']))+'</div>') if man.get('card_note') else ''
_cnote_home='' if globals().get('_cnote_folded') else _cnote_html  # 2:55: no double empty-state on home
# K18 (9/30 midnight QA): the Yesterday line must follow the BUILD date, not the manifest's bake
# date - after midnight the static man['yesterday'] lies (the Sep 29 card read "0-0 - no official
# picks" into Sep 30). Home line computes from the canonical history.json ledger for build-PT-date
# minus one; no entry means results pending when that date carried official picks (a card date in
# _yesterday_pending: the manifests/ snapshots and the live card, whatever card has replaced it
# since), else the day had no official picks. The line carries its date and those pending card
# dates for index_v2.js rpYesterdayLine, which recomputes it for a viewer on a later PT day.
# League strips hide while the manifest is stale (never show another day's results, the strip's own rule).
def _hist_yesterday(today=None):
    try:
        from zoneinfo import ZoneInfo as _ZI2
        _td = today or _dtc.datetime.now(_ZI2('America/Los_Angeles')).date().isoformat()
        _yd = (_dtc.date.fromisoformat(_td) - _dtc.timedelta(days=1)).isoformat()
        _hp = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'history.json')
        _days = json.load(open(_hp)).get('days') or []
        _d = next((x for x in _days if x.get('date') == _yd), None)
        if not _d or not _d.get('picks'):
            # no graded row is not proof of no picks: a date that carried official picks (its card in
            # manifests/ or still live, even after the next card replaced it) is ungraded - a grade
            # can land after midnight, or the in-order record write can be held - say so, never
            # '0-0 - no official picks'
            if _yd in _yesterday_pending():
                return 'results pending'
            return '0-0 - no official picks'
        _rec = str(_d.get('record') or '0-0')
        return _rec + ' \u00b7 ' + ' \u00b7 '.join(str(p.get('name','')).strip() + ' ' + str(p.get('result','')).strip() for p in _d['picks'] if p.get('name') and p.get('result'))
    except Exception:
        return None
def _yesterday_pending():
    # Card dates that carried official picks and have no graded history.json row (r3 review: once the
    # next card replaced manifest.json, an ungraded yesterday read '0-0 - no official picks'). Each
    # manifests/ snapshot counts under its card date by the builder's rule (_card_date_of: the most
    # common PT date across its picks' commence; a card with no readable commence counts under its
    # own ISO date), and so does the live manifest; a card with no picks, or a preview, is no
    # official card. Self-contained (test_yesterday_line.py runs it from source).
    import glob as _yg, re as _yre
    from collections import Counter as _YC
    from zoneinfo import ZoneInfo as _YZ
    _base = os.path.dirname(os.path.abspath(sys.argv[1]))
    def _cdate(m):
        if not isinstance(m, dict) or m.get('preview') is True:
            return None
        _ps = [p for p in (m.get('picks') or []) if isinstance(p, dict)]
        if not _ps:
            return None
        _ds = []
        for p in _ps:
            try:
                _t = _dtc.datetime.fromisoformat(str((p.get('game') or {}).get('commence') or '').replace('Z', '+00:00'))
            except ValueError:
                continue
            if _t.tzinfo is not None:
                _ds.append(_t.astimezone(_YZ('America/Los_Angeles')).date().isoformat())
        if _ds:
            return _YC(_ds).most_common(1)[0][0]
        _md = str(m.get('date') or '')
        return _md if _yre.fullmatch(r'\d{4}-\d{2}-\d{2}', _md) else None
    _carded = set()
    for _f in sorted(_yg.glob(os.path.join(_base, 'manifests', 'manifest-*.json'))) + [os.path.abspath(sys.argv[1])]:
        try:
            _c = _cdate(json.load(open(_f)))
        except Exception:
            continue
        if _c:
            _carded.add(_c)
    try:
        _graded = {str(x.get('date')) for x in (json.load(open(os.path.join(_base, 'history.json'))).get('days') or []) if x.get('picks')}
    except Exception:
        _graded = set()
    return sorted(_carded - _graded)
def _home_yes_attrs(today=None):
    # the Home line's own date (build PT date minus one) and the pending card dates, for the
    # view-time recompute (index_v2.js rpYesterdayLine); nothing when they cannot be worked out
    try:
        import html as _ya_html
        from zoneinfo import ZoneInfo as _ZI2
        _td = today or _dtc.datetime.now(_ZI2('America/Los_Angeles')).date().isoformat()
        _yd = (_dtc.date.fromisoformat(_td) - _dtc.timedelta(days=1)).isoformat()
        return ' data-ydate="%s" data-pending="%s"' % (_ya_html.escape(_yd), _ya_html.escape(' '.join(_yesterday_pending())))
    except Exception:
        return ''
def _yesterday_href(today=None):
    # The Home Yesterday line links to yesterday.html only while that page shows the day the line
    # describes. yesterday.html is rebuilt by record-final alone, so after PT midnight, and on a day
    # with no graded picks, it still shows an older day: the line then links to the full record.
    # build_history.py writes the latest graded days as data-date blocks and picks the viewer's PT
    # yesterday at view time, so a page carrying the line's day shows it; an older page carries a
    # static 'Yesterday - <label>' heading. record-final runs build_history.py before this builder.
    try:
        import html as _hy_html
        from zoneinfo import ZoneInfo as _ZI2
        _td = today or _dtc.datetime.now(_ZI2('America/Los_Angeles')).date().isoformat()
        _yd = (_dtc.date.fromisoformat(_td) - _dtc.timedelta(days=1)).isoformat()
        _base = os.path.dirname(os.path.abspath(sys.argv[1]))
        _days = json.load(open(os.path.join(_base, 'history.json'))).get('days') or []
        _d = next((x for x in _days if x.get('date') == _yd), None)
        if _d and _d.get('picks') and _d.get('label'):
            _yp = open(os.path.join(_base, 'yesterday.html')).read()
            if ('data-date="%s"' % _hy_html.escape(_yd)) in _yp or ('Yesterday - ' + _hy_html.escape(str(_d['label']))) in _yp:
                return 'yesterday.html'
    except Exception:
        pass
    return 'record.html'
_hy = _hist_yesterday()
_mstale = str(man.get('date') or '') < _dtc.datetime.now(__import__('zoneinfo').ZoneInfo('America/Los_Angeles')).date().isoformat()
_home_yes=(('<a class="yesrec home-yes" href="'+_yesterday_href()+'"'+_home_yes_attrs()+'>Yesterday: '+html.escape(str(_hy or man['yesterday']))+'</a>') if (_hy or man.get('yesterday')) else '')  # owner 3:02: Yesterday record sits ABOVE today's date on home; K18: computed from history.json at build time
def _ystr_for(_tab):
    _s=None if _mstale else _YBL.get(_tab)  # K18: stale manifest = another day's results - hide
    return ('<a class="yesrec" href="yesterday.html" style="display:block;text-decoration:none;color:inherit">Yesterday: '+html.escape(_s)+'</a>') if _s else ''
_units_line=(f'<div class="yesrec unitspl" id="rpUnits" data-bu="{html.escape(re.sub(r"[^0-9.+-]","",man["units_pl"]))}">Units: {html.escape(man["units_pl"])}</div>' if man.get('units_pl') else '')
_rw,_rl=man['record'].split('-')[0],man['record'].split('-')[1]
_navpct=''
try:
    _w0,_l0=int(_rw),int(_rl)
    if _w0+_l0>0: _navpct='<span>W/L <b id="rpNavPct">'+_pct_half_up(_w0,_l0,2)+'%</b></span>'
except Exception: _navpct=''
# header record strip tap opens the record panel (owner 10:55: strip tappable, units math
# under the units P/L, static body section removed - the tap replaces it).
_recpop_html=('<div class="recpop" id="rpRecPop" hidden>'
    '<div class="rpPopRec" id="rpRec" data-bw="'+html.escape(str(_rw))+'" data-bl="'+html.escape(str(_rl))+'">&rsquo;RixPicks Overall Record: '+html.escape(man['record'])+'</div>'
    +wl_pct_line(man['record'])+_units_line+'</div>')
# The bankroll unit-basis line (1u as a share of a bankroll) is gone from the whole site (owner,
# Oct 13): not in the record popover, not in the page head, not on any other page.
# Notice under the nav tab bar, on every tab (owner, Oct 13): customers are told plainly that picks
# do not go up every day - only when that day's games pass the system. One constant, no description
# of the system, no numbers. Wording changes from the chat still apply (slates/site_text.json works on
# this text like any other), so the words live here and nowhere else.
RP_SYSTEM_NOTICE='Picks go up only on days the games pass our system - some days there are none.'
assert not re.search(r'\d',RP_SYSTEM_NOTICE), 'the notice carries no numbers'
_system_notice_html='<div class="rpnotice" id="rpSystemNotice" role="note">'+html.escape(RP_SYSTEM_NOTICE)+'</div>'
# What the system is learning (owner directive, Oct 2: the site shows what the system is learning,
# in real time, as picks grade). A Home-only section next to News, read from the public ledger
# history.json. Day groups newest day first, at most 3; under each group's day label that day's own
# brief, then its graded picks' lessons newest-graded first (reverse ledger order: the grading chain
# appends as picks grade), at most 6 picks in all, each with its result and units. A day counts only
# when it has a graded pick (W/L/P); a graded day with a brief and no pick text still shows its brief;
# once 6 picks are shown no further day is opened. A pick's lesson is its `note` (learn_brief) or,
# when that is missing or left out, its `learning` (the record_final grading chain). This is the first
# paint; index_v2.js (rpLearnHtml/rpLearnPanel) re-reads history.json every 120 s while the page is
# visible and repaints the box by the same rules when the content changed. Public ledger fields only
# (pick name, result, units, note/learning, day brief and label). A text is left out whole, never cut
# into half a sentence, when it names money ('$', fullwidth U+FF04, small U+FE69, or the words
# dollar(s) / USD) or cannot be written as UTF-8 (a lone surrogate would crash the page write); a
# left-out text renders as if absent. Every value is HTML-escaped and its slashes entity-encoded, so
# no ledger text can read as markup or as a comment to scrub_shipped. history.json missing, unreadable
# or with nothing to show renders nothing: no heading, no empty box. Self-contained
# (scripts/test_learnings_panel.py runs it from source and checks the client renders the same).

def _site_overrides(page):
    """Wording, style and content changed on the Trinity chat, applied to every build (scripts/site_overrides.py
    reads slates/site_text.json, slates/site_style.css and slates/site_blocks.json from the site root). A tree
    without the module builds unchanged."""
    _p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'site_overrides.py')
    if not os.path.exists(_p):
        return page
    try:
        import importlib.util as _iu
        _spec = _iu.spec_from_file_location('site_overrides', _p)
        _m = _iu.module_from_spec(_spec)
        _spec.loader.exec_module(_m)
        return _m.apply(page, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    except Exception as e:
        sys.stderr.write('NOTE site overrides not applied (%s)\n' % (e,))
        return page


def trinity_entry():
    """The Trinity tab's panel: her chat, what the system does, and what she will not do. Read from trinity/ so the
    markup, the style and the script live in one place and every build carries the same tab. No yesterday strip
    and no "Today's picks" header: she is not a league."""
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    read = lambda n: open(os.path.join(root, 'trinity', n), encoding='utf-8').read()
    try:
        return '<style>' + read('trinity.css') + '</style>' + read('panel.html') + '<script>' + read('trinity.js') + '</script>'
    except OSError as e:
        # A tree without trinity/ (the fixtures build in throwaway trees) still builds; the tab says so plainly.
        # The health gate fails a published index.html whose Trinity panel has no chat in it, so this can never
        # reach the live site unnoticed.
        sys.stderr.write('NOTE trinity/ not readable (%s): the Trinity tab is built as unavailable\n' % (e,))
        return '<div class="tr-unavailable"><p>Trinity is not available right now.</p></div>'


def _learnings_html(hist_path, max_picks=6, max_days=3):
    import html as _lh, json as _lj, re as _lr
    try:
        with open(hist_path) as _f:
            _days = _lj.load(_f).get('days')
    except Exception:
        return ''
    if not isinstance(_days, list):
        return ''
    _days = sorted((d for d in _days if isinstance(d, dict) and isinstance(d.get('picks'), list)),
                   key=lambda d: str(d.get('date') or ''), reverse=True)
    # ASCII word boundaries and case folding, the same as the client's /.../i
    _money = _lr.compile(r'[$\uff04\ufe69]|(?<![A-Za-z])(?:dollars?|usd)(?![A-Za-z])', _lr.I | _lr.A)
    def _t(v):
        # the client's trim set: str.isspace() plus U+FEFF (JS trim() plus U+001C-U+001F, U+0085)
        s = _lr.sub(r'^[\s\ufeff]+|[\s\ufeff]+\Z', '', v) if isinstance(v, str) else ''
        try:
            s.encode('utf-8')
        except UnicodeEncodeError:
            return ''
        return '' if _money.search(s) else s
    def _e(s):
        return _lh.escape(s, quote=True).replace('/', '&#47;')
    def _graded(p):
        return isinstance(p, dict) and p.get('result') in ('W', 'L', 'P')
    out, n, g = '', 0, 0
    for d in _days:
        if n >= max_picks or g >= max_days:
            break
        if not any(_graded(p) for p in d['picks']):
            continue
        body = ('<div class="lnbrief">' + _e(_t(d.get('brief'))) + '</div>') if _t(d.get('brief')) else ''
        for p in reversed(d['picks']):
            if n >= max_picks:
                break
            if not _graded(p):
                continue
            name, text = _t(p.get('name')), (_t(p.get('note')) or _t(p.get('learning')))
            if not (name and text):
                continue
            r = p['result']
            body += ('<div class="lnitem"><div class="lnhead"><span class="lnres ' + r + '">' + r + '</span>'
                     '<span class="lnname">' + _e(name) + '</span>'
                     + (('<span class="lnunits">' + _e(_t(p.get('units'))) + '</span>') if _t(p.get('units')) else '')
                     + ('<span class="lntag">added after kickoff</span>' if p.get('added_after_kickoff') is True else '')
                     + '</div><div class="lnnote">' + _e(text) + '</div></div>')
            n += 1
        if body:
            out += '<div class="lnday">' + _e(_t(d.get('label')) or _t(d.get('date'))) + '</div>' + body
            g += 1
    if not out:
        return ''
    return ('<div class="sect home-only" id="rpLearnHead" style="margin-top:18px">What the system is learning</div>\n'
            '<div class="card learn home-only" id="rpLearn" aria-live="polite">' + out + '</div>\n')
_learn_html = '' and _learnings_html(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'history.json'))
_tail_html=('<div class="foot">Bet responsibly. <span class="rpstate-link" id="rpStateLabel" onclick="rpEdit()">Share/update location</span></div>')
if _V2:
    INDEX_V2_CSS=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'index_v2.css')).read()
    # NEWS-ART-GUARD (2:03 zero-height news art bug): news carousel slides are height:auto since the
    # 12:21 clip fix, so .carimg MUST NOT size itself with height:100% (collapses to 0 against an
    # auto-height flex anchor). Require a definite sizing mechanism on the base .carimg rule:
    # align-self:stretch (desktop contract) or a fixed px height. Fail the build loudly, never ship blank art.
    import re as _reg
    _m=_reg.search(r'\.carimg\{([^}]*)\}', INDEX_V2_CSS)
    assert _m, 'NEWS-ART-GUARD: no base .carimg rule found in index_v2.css'
    _rule=_m.group(1)
    assert ('height:100%' not in _rule), 'NEWS-ART-GUARD: .carimg uses height:100% - collapses to 0 on auto-height slides (2:03 bug)'
    assert ('align-self:stretch' in _rule) or _reg.search(r'height:\\d+px', _rule), 'NEWS-ART-GUARD: .carimg has no definite sizing mechanism (need align-self:stretch or fixed px height)'
    # GAMES-LOAD-GUARD (2:13 intermittent-load bug): the section must never again gate on one
    # all-or-nothing barrier without timeouts, and card_note must never render as raw plain text.
    INDEX_V2_JS_CHK=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'index_v2.js')).read()
    assert 'Promise.all(games.map' not in INDEX_V2_JS_CHK, 'GAMES-LOAD-GUARD: all-or-nothing games barrier is back (2:13 bug)'
    assert 'AbortController' in INDEX_V2_JS_CHK and '259200000' in INDEX_V2_JS_CHK, 'GAMES-LOAD-GUARD: per-league timeout or 72h window missing'
    assert '.cardnote' in INDEX_V2_CSS, 'CARD-NOTE-GUARD: .cardnote style missing - card_note would render raw (2:12 bug)' 
    INDEX_V2_JS=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'index_v2.js')).read()
    def _tab_of_lg(lg):
        if lg=='football/college-football': return ('ncaaf','NCAAF',lg)
        if lg=='football/nfl': return ('nfl','NFL',lg)
        if lg=='baseball/mlb': return ('mlb','MLB',lg)
        if lg=='basketball/nba': return ('nba','NBA',lg)
        if lg in ('tennis','tennis/atp','tennis/wta'): return ('tennis','Tennis',lg)
        if lg=='basketball/mens-college-basketball': return ('ncaab','NCAAB',lg)
        if lg=='basketball/wnba': return ('wnba','WNBA',lg)
        if lg=='hockey/nhl': return ('nhl','NHL',lg)
        if lg=='soccer/usa.1': return ('mls','MLS',lg)
        if lg=='soccer/usa.nwsl': return ('nwsl','NWSL',lg)
        if lg=='golf/pga': return ('pga','PGA',lg)
        if lg in ('racing/nascar-premier','racing/nascar'): return ('nascar','NASCAR',lg)
        if lg in ('mma/ufc','boxing'): return ('ufcboxing','UFC/Boxing',lg)
        lbl=LG_LABEL.get(lg) or (lg.split('/')[-1].replace('-',' ').title() if lg else 'Other')
        return (re.sub(r'[^a-z0-9]','',lbl.lower()) or 'other', lbl, lg)
    # LEAGUE BINDING (owner, 2026-10-07: "Each leagues picks should be in their proper league tabs, no matter where
    # they comes from. System picks stay on the home page and go to their proper league tabs too." / "There should
    # never be duplicate league tabs."). A pick from any source binds to a league tab key only from what its data
    # says: a league / sport / espn_league field on the leg, else on its ticket or card, else the kind or contract of
    # a feed that carries one league (the Dingers feed is MLB home runs; kind "nfl-anytime-td" is NFL). Never from a
    # team name. A field naming a league this site has no tab for, or two fields naming two leagues, binds nothing.
    # The page binds the same way from the same token table (window.rpLg, _LG_JS below), so a pick added to a feed
    # after this build still reaches its league tab when that tab exists; this build opens a tab for every league
    # that has a pick from any source today. A pick that binds to no league stays on its source tab only and is
    # listed in a LEAGUE BIND NOTE on stderr.
    _LG_TOK={};_LG_ORDER=[];_LG_LBL={};_LG_ESPN={}
    for _code,_cv in _CLG.items():
        _esp=_cv.get('espn') or ('boxing' if _code.lower()=='boxing' else '')
        if not _esp: continue
        _tk,_tl,_=_tab_of_lg(_esp)
        if _tk=='other': continue
        for _t in (_code,_esp,_tk): _LG_TOK[_t.strip().lower()]=_tk
        if _tk not in _LG_ORDER: _LG_ORDER.append(_tk);_LG_LBL[_tk]=_tl;_LG_ESPN[_tk]=_esp
    def _lg_one(o):
        # (key, problem) for the league one object names itself; (None, None) when it names none
        if not isinstance(o,dict): return None,None
        ks=[]
        for f in ('league','sport','espn_league'):
            v=o.get(f)
            if v is None or v=='': continue
            k=_LG_TOK.get(str(v).strip().lower())
            if not k: return None,'%s %r is no league this site has a tab for'%(f,str(v)[:40])
            if k not in ks: ks.append(k)
        if len(ks)>1: return None,'names two leagues (%s)'%', '.join(ks)
        return (ks[0] if ks else None),None
    def _lg_of(item,contract=None):
        # every league tab key one pick, ticket or card belongs to: each leg's own league, else the item's, else
        # the feed's contract; a ticket with legs in two leagues belongs to both (it shows whole in each)
        own,bad=_lg_one(item)
        if bad: return [],bad
        own=own or contract
        legs=[l for l in (item.get('legs') if isinstance(item,dict) and isinstance(item.get('legs'),list) else []) if isinstance(l,dict)]
        out=[];loose=[]
        for _i,_l in enumerate(legs):
            k,b=_lg_one(_l)
            if b: loose.append('leg %d: %s'%(_i+1,b));continue
            k=k or own
            if not k: loose.append('leg %d names no league'%(_i+1));continue
            if k not in out: out.append(k)
        if not legs and own: out=[own]
        return out,('; '.join(loose) or None)
    def _lg_kind(kind):
        return _LG_TOK.get(str(kind or '').split('-')[0].strip().lower())
    def _lg_read(p):
        # a feed's top object, or None when it is missing, unreadable or not an object: a guest feed never stops the card
        try: _j=json.load(open(p))
        except Exception: return None
        return _j if isinstance(_j,dict) else None
    def _lst(x): return x if isinstance(x,list) else []
    def _dct(x): return x if isinstance(x,dict) else {}
    _LG_PICKS=[]  # one row per pick shown today: source, id, league keys
    _LG_NOTES=[]
    def _lg_bind(src,pid,item,contract=None):
        ks,prob=_lg_of(item,contract)
        _LG_PICKS.append({'src':src,'id':str(pid),'lgs':ks})
        if not ks: _LG_NOTES.append('%s %s binds to no league (%s): it stays on its source tab only'%(src,pid,prob or 'its data names none'))
        elif prob: _LG_NOTES.append('%s %s: %s; the whole item still shows in %s'%(src,pid,prob,', '.join(ks)))
    def _lg_sources():
        import datetime as _dt
        from zoneinfo import ZoneInfo as _ZI
        _now=_dt.datetime.now(_ZI('America/Los_Angeles'))
        _td=_now.date().isoformat();_t8=int(_now.strftime('%Y%m%d'))
        # Wooder Ice tickets (slates/wooder_tickets.json): every ticket renders, none expires on the page
        for t in _lst((_lg_read('slates/wooder_tickets.json') or {}).get('tickets')):
            if isinstance(t,dict): _lg_bind('wooder_tickets',t.get('id') or t.get('title') or '?',t)
        # Wooder Ice combos (wooder_combos.json): the ones the page shows today (rpComboFresh, same rule)
        for c in _lst((_lg_read('slates/wooder_combos.json') or {}).get('combos')):
            if not isinstance(c,dict) or c.get('status')=='expired': continue
            if c.get('futures') is not True:
                _d=c.get('date') or c.get('game_date') or ''
                _m=re.search(r'(\d{4})-?(\d{2})-?(\d{2})',str(_d)) if _d else None
                _n=int(''.join(_m.groups())) if _m else 0
                if not _n:
                    _m=re.search(r'(\d{4})(\d{2})(\d{2})\s*$',str(c.get('id') or ''))
                    _n=int(''.join(_m.groups())) if _m else 0
                if not (_n>0 and _n>=_t8): continue
            _lg_bind('wooder_combos',c.get('id') or c.get('title') or '?',c)
        # Wooder Ice batch tickets and the NFL ideas: a today-dated file's cards with a title and legs
        _j=_lg_read('slates/wooder_batch.json')
        if isinstance(_j,dict) and _j.get('date')==_td:
            for cd in _lst(_j.get('cards'))[:10]:
                if isinstance(cd,dict) and cd.get('title') and cd.get('legs'): _lg_bind('wooder_batch',cd.get('id') or cd['title'],cd)
        _j=_lg_read('slates/nfl_ideas.json')
        if isinstance(_j,dict) and _j.get('date')==_td:
            for cd in _lst(_j.get('cards'))[:10]:
                if isinstance(cd,dict) and cd.get('title') and cd.get('legs'): _lg_bind('nfl_ideas',cd.get('id') or cd['title'],cd,'nfl')
        # Wooder Ice first-TD picks: each pick's own league field (the feed names no league of its own)
        for p in _lst((_lg_read('slates/wooder_first_td.json') or {}).get('picks')):
            if isinstance(p,dict) and p.get('player') and p.get('market') and p.get('american'): _lg_bind('wooder_first_td',p['player'],p)
        # Dingers Only: a today-dated MLB home-run feed (its tracker reads the ESPN MLB scoreboard)
        _j=_lg_read('slates/wooder_dingers.json')
        if isinstance(_j,dict) and _j.get('date')==_td:
            for p in _lst(_j.get('picks'))[:10]:
                if isinstance(p,dict) and all(p.get(_f) for _f in ('player','team','matchup','time','market')): _lg_bind('wooder_dingers',p['player'],{},'mlb')
        # the Wooder Ice slates that name their league in "kind", shown when the page shows them
        _j=_lg_read('slates/nfl_latest.json')
        if isinstance(_j,dict) and _j.get('version')==1:
            try: _age=(_dt.datetime.now(_dt.timezone.utc)-_dt.datetime.fromisoformat(str(_j.get('generated_at')).replace('Z','+00:00'))).total_seconds()
            except Exception: _age=0
            _dk=_dct(_j.get('dk'));_ka=_dct(_j.get('kalshi'))
            if _age<=4*24*3600 and (_dk.get('singles') or _dk.get('parlays') or _ka.get('top10') or _dct(_ka.get('bankroll_builder')).get('picks')):
                _lg_bind('nfl_latest',_j.get('window') or 'slate',{},_lg_kind(_j.get('kind')))
        _j=_lg_read('slates/nfl_night.json')
        if isinstance(_j,dict) and _j.get('version')==1 and _j.get('window')=='sun-night' and (_dct(_j.get('dk')).get('singles') or _dct(_j.get('kalshi')).get('game_lines') or _j.get('sgp_idea')):
            _lg_bind('nfl_night',_j.get('window'),{},_lg_kind(_j.get('kind')))
        _j=_lg_read('slates/nfl_night_sgp.json')
        if isinstance(_j,dict) and _j.get('version')==1 and _j.get('kind')=='nfl-sgp-idea' and _j.get('status')=='idea_only' and _j.get('combined_price') is None and isinstance(_j.get('legs'),list) and len(_j['legs'])==8 and _j.get('matchup')=='LAR @ DEN':
            _lg_bind('nfl_night_sgp',_j.get('matchup'),{},_lg_kind(_j.get('kind')))
        _j=_lg_read('slates/wnba_sgp_idea.json')
        if isinstance(_j,dict) and _j.get('version')==1 and _j.get('kind')=='wnba-sgp-idea' and _j.get('status')=='idea_only' and _j.get('combined_price') is None and isinstance(_j.get('legs'),list) and len(_j['legs'])==3:
            _lg_bind('wnba_sgp_idea',_j.get('matchup'),{},_lg_kind(_j.get('kind')))
        # the futures book (futures.json): every open futures pick, by its league field
        for f in _lst(FUT):
            if isinstance(f,dict) and not f.get('settlement'): _lg_bind('futures',f.get('id') or f.get('team') or '?',{'league':f.get('league')})
        # the Wooder Ice rolling record is a graded record, not a pick feed: it stays on the Wooder tab
        _rec=_lg_read('slates/wooder_record.json')
        if isinstance(_rec,dict) and isinstance(_rec.get('picks'),list):
            _LG_NOTES.append('wooder_record: the Wooder Ice graded record (%d entries) is a record, not a pick feed, and names no league: it stays on the Wooder tab only'%len(_rec['picks']))
    try: _lg_sources()
    except Exception as _e: _LG_NOTES.append('a source feed could not be read (%s): picks not bound here stay on their source tab'%(_e,))
    _LG_SRC_KEYS=[k for k in _LG_ORDER if any(k in r['lgs'] for r in _LG_PICKS)]
    print('LEAGUE TABS: '+('; '.join('%s <- %s'%(k,', '.join('%s (%d)'%(src,n) for src,n in sorted({(r['src'],sum(1 for x in _LG_PICKS if x['src']==r['src'] and k in x['lgs'])) for r in _LG_PICKS if k in r['lgs']}))) for k in _LG_SRC_KEYS) or 'no source binds a pick to a league today'),file=sys.stderr)
    for _n in _LG_NOTES: print('LEAGUE BIND NOTE: '+_n,file=sys.stderr)
    _LG_JS=(r'window.rpLg=(function(){var T=__T__,L=__L__,E=__E__,F=["league","sport","espn_league"];'
     r'function one(o){if(!o||typeof o!=="object")return [null,0];var ks=[];for(var i=0;i<F.length;i++){var v=o[F[i]];if(v==null||v==="")continue;var k=T[String(v).trim().toLowerCase()];if(!k)return [null,1];if(ks.indexOf(k)<0)ks.push(k);}return ks.length>1?[null,1]:[ks[0]||null,0];}'
     r'function legs(it){return (it&&typeof it==="object"&&Array.isArray(it.legs))?it.legs.filter(function(l){return l&&typeof l==="object";}):[];}'
     r'function of(it,c){var o=one(it);if(o[1])return [];var own=o[0]||c||null,out=[],ls=legs(it);ls.forEach(function(l){var r=one(l);if(r[1])return;var k=r[0]||own;if(k&&out.indexOf(k)<0)out.push(k);});if(!ls.length&&own)out.push(own);return out;}'
     r'function leg(it,l){var o=one(it);if(o[1])return null;var r=one(l);return r[1]?null:(r[0]||o[0]||null);}'
     r'function kind(s){return T[String(s==null?"":s).split("-")[0].trim().toLowerCase()]||null;}'
     r'function attr(it,c){var ks=of(it,c);return ks.length?" data-rplg=\""+ks.join(" ")+"\"":"";}'
     r'function markKind(el,s){var k=kind(s);if(el&&k)el.setAttribute("data-rplg",k);return k;}'
     r'function names(ks){return (ks||[]).map(function(k){return L[k]||k;});}'
     r'return {of:of,leg:leg,kind:kind,attr:attr,markKind:markKind,names:names,espn:function(k){return E[k]||"";}};})();'
    ).replace('__T__',json.dumps(_LG_TOK,separators=(',',':'),sort_keys=True)).replace('__L__',json.dumps(_LG_LBL,separators=(',',':'),sort_keys=True)).replace('__E__',json.dumps(_LG_ESPN,separators=(',',':'),sort_keys=True))
    def _lg_fut_html(key):
        # a league tab lists that league's open futures picks (futures.json), in the futures rows' own look, linked
        # to the futures page; a team already in a "New futures" / "Futures live today" row (rpFutTail, which this
        # tab shows) is not listed twice. Not on Home: Home keeps its futures link and rows.
        _got=globals().get('_fwgot') or set()
        _rows=[]
        for f in _lst(FUT):
            if not isinstance(f,dict) or f.get('settlement') or f.get('team') in _got: continue
            if key not in _lg_of({'league':f.get('league')})[0]: continue
            _mk=str(f.get('market') or '')
            _lb='SB' if 'Super Bowl' in _mk else (_mk[:-9] if _mk.endswith(' Champion') else _mk)
            _ld=((_CLG.get(str(f.get('league') or '')) or {}).get('logo_dir'))
            _im=('<img src="https://a.espncdn.com/i/teamlogos/%s/500/%s.png" style="width:20px;height:20px;vertical-align:-4px;margin-right:7px" onerror="this.remove()">'%(html.escape(_ld),html.escape(str(f['abbr'])))) if (_ld and f.get('abbr')) else ''
            _rows.append('<a href="futures.html?v={build_sha}" style="text-decoration:none;color:inherit"><div class="pick">%s<b>%s</b> <span style="color:#8a8f98;font-size:12px">futures: %s &middot; %s</span></div></a>'%(_im,html.escape(str(f.get('team') or '')),html.escape(_lb),html.escape(str(f.get('odds') or ''))))
        return ('<div class="rplgfut"><div class="sect" style="margin-top:22px">Futures</div>'+''.join(_rows)+'</div>') if _rows else ''
    # 9/27 9:40:49 (Dardan, verbatim): "Only have leagues show up that have picks for the
    # day." NO hardcoded always-on tabs - a league's tab renders only when it has a pick on
    # today's card (its row header in _row_lgs appends it below). No pick = tab hidden.
    # Supersedes the 9:40 all-13-always-show direction (reversed one minute later).
    _CANON_TABS=[]
    _panels={}
    for _lg,_h in zip(_row_lgs,rows):
        _k,_lbl,_esp=_tab_of_lg(_lg)
        _panels.setdefault(_k,[]).append(_h)
    RP_TABS=[{'key':k,'label':l,'espn':e} for k,l,e in _CANON_TABS]
    _canon_keys=[t['key'] for t in RP_TABS]
    for _lg,_h in zip(_row_lgs,rows):
        _k,_lbl,_esp=_tab_of_lg(_lg)
        if _k!='other' and _k not in _canon_keys and not any(t['key']==_k for t in RP_TABS):
            RP_TABS.append({'key':_k,'label':_lbl,'espn':_esp})
    # Then every league with a pick from another source today (league binding above), in config_leagues order,
    # never a second tab for a league the card already opened.
    _LG_SRC_ONLY=[]
    for _k in _LG_SRC_KEYS:
        if not any(t['key']==_k for t in RP_TABS):
            RP_TABS.append({'key':_k,'label':_LG_LBL[_k],'espn':_LG_ESPN[_k]});_LG_SRC_ONLY.append(_k)
    # futures/watch data-espn no longer appends nav tabs (9:40:49 rule: picks only) -
    # futures/combo content renders globally in <main>, never tab-scoped, so nothing orphans.
    # Home is fixed; league tabs above are pick-bearing only.
    _cxesp=','.join(sorted(set(re.findall(r'data-espn="([^"]+)"',parlay_html))))
    _combo_wrap=('<div id="rpComboTail" data-cx-espn="'+_cxesp+'">'+parlay_html+'</div>') if parlay_html else ''
    _fut_wrap=('<div id="rpFutTail" class="home-only">'+fut_watch_html+'</div>') if fut_watch_html else ''
    # Wooder Ice guest tab (12:25 design-approved via main, scope settled 12:25:40): ALL Wooder NFL
    # guest content moves here from the NFL tab (slate+countdown, combos, tickets, Kincaid update, builders).
    # Shared data: same slates/*.json hydration, no divergent state. Dingers stays on the MLB tab.
    # Oct 5: NFL tab shows only on days with NFL content - a card pick (tab already built above) OR a dated,
    # non-empty slates/nfl_ideas.json (client-checked; the tab link ships hidden and is revealed only then).
    # Keeps the 9/27 9:40:49 pick-days-only rule: no NFL content, no visible NFL tab.
    _nfl_synth=not any(t['key']=='nfl' for t in RP_TABS)
    if _nfl_synth: RP_TABS.append({'key':'nfl','label':'NFL','espn':'football/nfl'})
    # Always-on core sport tabs (design owner 2026-10-05: NCAAF and NBA stay in nav even with no
    # games/picks; reconfirmed 2026-12-10 - the nav collapsing when feeds empty is the bug):
    # nfl/ncaaf/nba/nhl/ncaab keep their tab and an empty-state panel with no picks today.
    # Tennis dropped from always-on (owner 2026-12-10: hide the Tennis tab); it still appears
    # on days with a tennis pick, via the pick-days rule above.
    # They join the source-only set so the empty copy and league-share CSS match pick-days behavior.
    # The dated NBA module (nba-dec10.js, loaded by active-day.js) mounts into #st-nba client-side,
    # so that tab/panel must exist on every build. Other leagues keep the 9/27 pick-days rule.
    for _k in ('nfl','ncaaf','nba','nhl','ncaab'):
        if _k in _LG_LBL and not any(t['key']==_k for t in RP_TABS):
            RP_TABS.append({'key':_k,'label':_LG_LBL[_k],'espn':_LG_ESPN[_k]});_LG_SRC_ONLY.append(_k)
    RP_TABS.append({'key':'wooder','label':'Picks from Wooder Ice','espn':''})

    # Archived tickets are retained as data but have no public tab.
    # Trinity, far right, right after Past Tickets (owner, 2026-10-07: "A Trinity tab right at the top where the
    # other tabs are, just on the far right, right after Past Tickets"). She is who visitors talk to; UltRix is
    # the algorithm she runs on and the only thing she answers from.
    RP_TABS.append({'key':'trinity','label':'Trinity','espn':''})
    # Home is a view over the existing league panels, not a second copy of card markup.
    # It therefore inherits the exact pick order, links, IDs and live updates from each tab.
    RP_TABS.insert(0, {'key':'home','label':'Home','espn':''})
    _tk_all=[t['key'] for t in RP_TABS]
    assert len(_tk_all)==len(set(_tk_all)), 'LEAGUE TABS: a tab repeats (%s) - one tab per league, always'%','.join(_tk_all)
    assert _tk_all[-1]=='trinity', "LEAGUE TABS: Trinity's tab is not the last tab (%s)"%','.join(_tk_all)
    # Where a league's picks show (owner, 2026-10-07): its league tab shows its own panel - the card's picks for that
    # league, its futures - and, from the Wooder Ice panels (#st-wooder, and #st-ding for Dingers), every section and
    # item whose data names that league (data-rplg, set by each module as it renders). Those panels keep their own
    # look and their source label; on the league tab only the items for that league show, plus the Wooder Ice label
    # and its fine-print note (.rpkeep). One node per pick, shown in each place it belongs: no copy, no second id.
    # A section binds as a whole (.rpsec[data-rplg]) or by its items (.rpbox > [data-rplg]).
    _LG_SHARE_CSS='body.tab-home .rplgfut{display:none}'
    for _k in [t['key'] for t in RP_TABS if t['key'] in _LG_LBL]:
        for _p in (('#st-ding',) if _k=='nfl' else ('#st-wooder','#st-ding')):
            _LG_SHARE_CSS+=('body.tab-%s %s:has([data-rplg~="%s"]){display:block}'
                            'body.tab-%s %s>:not(.rpsec):not(.rpkeep){display:none!important}'
                            'body.tab-%s %s .rpsec:not([data-rplg~="%s"]):not(:has([data-rplg~="%s"])){display:none!important}'
                            'body.tab-%s %s .rpbox>:not([data-rplg~="%s"]){display:none!important}')%(_k,_p,_k,_k,_p,_k,_p,_k,_k,_k,_p,_k)
    _LG_SHARE_HEAD='<style id="rpLgShare">'+_LG_SHARE_CSS+'</style><script>'+_LG_JS+'</script>'
    # Past Tickets archive (1:33 spec via main, owner full-control): completed/removed picks
    # and tickets with All/Won/Lost filters. Original selection, result, provenance preserved -
    # nothing deleted, just moved. BOUGHT stays visually distinct from SUGGESTED forever; voids render
    # as their own state, never forced Won/Lost; no settlement/payout implications. Client-hydrated
    # from slates/past_tickets.json; honest empty/unavailable states, nothing invented.
    # PAST_HIDE_MONEY (public-card rule, owner option): True hides dollar amounts (a " - " clause
    # carrying one is dropped, venue/odds kept) and bankroll wording at RENDER time only - the
    # archived entries stay exactly as stored. False shows the stored text verbatim.
    PAST_HIDE_MONEY = True
    past_entry=(
    r'<div class="hp-wrap"><div class="hp-head"><h1>History</h1>'
    r'<p>Every completed and removed Wooder Ice pick and ticket, with the original legs and result. Nothing is deleted. Open a ticket for its legs, and open its full record for sources.</p></div>'
    r'<div class="hp-filters" role="group" aria-label="Filter tickets"><div class="hp-chips" id="rpPastBar"></div>'
    r'<div class="hp-selects"><label class="hp-sr" for="rpPastSport">Sport</label><select class="hp-select" id="rpPastSport"><option value="all">All sports</option></select>'
    r'<label class="hp-sr" for="rpPastPlaced">Placed</label><select class="hp-select" id="rpPastPlaced"><option value="all">All placement states</option><option value="unknown">Unknown only</option><option value="placed">Placed only</option><option value="reported">Placement reported only</option><option value="bought">Bought only</option><option value="not-placed">Not placed only</option></select></div></div>'
    r'<div id="rpPastBox" class="hp-list"></div>'
    r'<p class="hp-empty" id="rpPastEmpty" hidden>No tickets match these filters.</p>'
    r'<button class="hp-more" id="rpPastMore" type="button" hidden>Show more tickets</button>'
    r'<details class="hp-how"><summary>How results are graded'
    r'<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg></summary>'
    r'<ul>'
    r'<li><strong>Placed</strong> means Wooder Ice reported placing the ticket. Fill and settlement are not independently verified.</li>'
    r'<li><strong>Bought</strong> means the archive records the ticket as bought on the named venue. <strong>Legacy bought</strong> entries carry no surviving placement report. Fill and settlement are not independently verified for either.</li>'
    r'<li><strong>Not placed</strong> tickets were never placed by Wooder Ice. No wager. Prices are shown only when retained in the archive.</li><li><strong>Placement reported</strong> means Wooder Ice reported the placement. Only selection results are recorded here; fills and settlement are not verified.</li>'
    r'<li><strong>Unknown</strong> entries carry no surviving placement record either way - no surviving report is not evidence of non-placement.</li><li><strong>Final stats</strong> shown on a leg row come from the archived record or the cited official source in the entry. Legs without a surviving stat stay unmarked.</li>'
    r'<li>Legs are graded against official ESPN finals and, where available, Kalshi settlement. One failed leg ends the whole parlay; other legs may be left ungraded.</li>'
    r'<li>Counts are pick and card results, not wager or payout accounting. Prices are rounded screenshot references, not executable quotes.</li>'
    r'</ul></details></div>'
    r'<script>(function(){'
    r'var box=document.getElementById("rpPastBox"),bar=document.getElementById("rpPastBar");if(!box||!bar)return;'
    r'var HIDE='+('1' if PAST_HIDE_MONEY else '0')+r',MONEY=/\$\s?\d/,PAGE=25;'
    r'function pub(s){s=String(s==null?"":s);if(HIDE!=1)return s;if(MONEY.test(s))s=s.split(" - ").filter(function(p){return !MONEY.test(p);}).join(" - ");return s.replace(/\bbankroll\s+builder\b/gi,"Combo").replace(/\s*\bbankroll\b\s*/gi," ").replace(/\s{2,}/g," ").trim();}'
    r'function esc(s){var M={"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"};return pub(s).replace(/[&<>"]/g,function(c){return M[c];});}'
    r'var ALL=[],FILT="all",SPORT="all",PLACED="all",SHOWN=PAGE;'
    r'var sportSel=document.getElementById("rpPastSport"),placedSel=document.getElementById("rpPastPlaced"),emptyEl=document.getElementById("rpPastEmpty"),moreBtn=document.getElementById("rpPastMore");'
    r'var SLBL={nfl:"NFL",nba:"NBA",ncaaf:"NCAAF",ncaab:"NCAAB",mlb:"MLB",nhl:"NHL",wnba:"WNBA",soc:"SOCCER",multi:"MULTI",other:"OTHER"};'
    r'var SORD=["nfl","nba","ncaaf","ncaab","mlb","nhl","wnba","soc","multi","other"];'
    r'var CHEV="<svg class=\"hp-chev\" aria-hidden=\"true\" width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M6 9l6 6 6-6\"/></svg>";'
    r'function resOf(e){var r=String(e.result||"").toLowerCase();return (r==="won"||r==="lost"||r==="void")?r:"other";}'
    r'function placedOf(e){if(e.selection_only===true&&e.placement_provenance==="reported")return ["reported","Placement reported"];if(e.selection_only===true&&e.placement_provenance==="not_placed")return ["not-placed","Not placed"];var st=String(e.status||"");if(e.origin==="bought"){if(/reported/i.test(st)||e.placement_reported===true)return ["bought","Bought"];return ["bought","Legacy bought"];}var blob=st+" "+String(e.title||"")+" "+String(e.detail||"")+" "+String(e.placement_note||"")+" "+String(e.reason||"");if(/\bnot placed\b/i.test(blob))return ["not-placed","Not placed"];if(e.placement_reported===true||/\bplaced\s*-\s*reported\b/i.test(blob)||/\breported[-\s]placed\b/i.test(blob)||/reported|placed/i.test(String(e.origin||"")))return ["placed","Placed"];return ["unknown","Unknown"];}'
    r'function lgUrl(u){var m=String(u||"").match(/\/sports\/([a-z]+)\/([a-z0-9.-]+)/i);if(!m)return "";var s=m[1].toLowerCase(),l=m[2].toLowerCase();if(s==="football")return l==="nfl"?"nfl":"ncaaf";if(s==="basketball")return l==="nba"?"nba":(l==="wnba"?"wnba":"ncaab");if(s==="hockey")return "nhl";if(s==="baseball")return "mlb";if(s==="soccer")return "soc";return "";}'
    r'function sportOf(e){var lg={},n=0,k;(e.legs||[]).forEach(function(l){k=String(l.league||"").toLowerCase();if(k==="cfb")k="ncaaf";if(!k)k=lgUrl(l.game_source_url);if(k&&!lg[k]){lg[k]=1;n++;}});if(n>1)return "multi";if(n===1)return Object.keys(lg)[0];(e.source_urls||[]).forEach(function(u){k=lgUrl(u);if(k&&!lg[k]){lg[k]=1;n++;}});if(n>1)return "multi";if(n===1)return Object.keys(lg)[0];var t=String(e.title||"").toLowerCase();if(/^multisport/.test(t))return "multi";var m=t.match(/^(nfl|nba|ncaaf|nhl|mlb|wnba|soccer)\b/);if(m)return m[1]==="soccer"?"soc":m[1];var p=String(e.provenance||"").toLowerCase();if(/dingers|home run|mlb|baseball/.test(p)||/home run/.test(t))return "mlb";if(/wnba/.test(p))return "wnba";if(/nba/.test(p))return "nba";if(/nfl|football/.test(p))return "nfl";if(/nhl|hockey/.test(p))return "nhl";if(/soccer/.test(p))return "soc";if(/touchdown|\btd\b/i.test(t))return "nfl";return "other";}'
    r'function dayOf(e){var d=String(e.date||e.original_date||"");if(!/^\d{4}-\d{2}-\d{2}$/.test(d))d=String(e.archived_at||"").slice(0,10);return /^\d{4}-\d{2}-\d{2}$/.test(d)?d:"";}'
    r'function dayLbl(d){if(!d)return "Earlier";var p=d.split("-");var dt=new Date(Date.UTC(+p[0],+p[1]-1,+p[2]));return dt.toLocaleDateString("en-US",{timeZone:"UTC",weekday:"long",month:"short",day:"numeric"});}'
    r'function titleOf(e){var t=String(e.title||"Archived pick");var m=t.match(/^(NFL|NBA|NCAAF|MLB|NHL|WNBA|MULTISPORT|SOCCER)\s+-\s+/);return m?t.slice(m[0].length):t;}'
    r'function subOf(e){var ls=e.legs||[];if(!ls.length)return "";var mu={};ls.forEach(function(l){if(l.matchup)mu[l.matchup]=1;});var ms=Object.keys(mu);var g=ms.length>1?(ms.length+" games"):(ms[0]||"");return (g?g+" \u00b7 ":"")+ls.length+" leg"+(ls.length>1?"s":"");}'
    r'function mkLbl(l){var s=l.stat_label?String(l.stat_label):(l.final_stat_key?String(l.final_stat_key).replace(/_/g," "):"");if(!s){var m=String(l.market||"").match(/^\d+(?:\.\d+)?\+\s+([A-Za-z ]+)$/);if(m)s=m[1].toLowerCase();}if(!s&&l.stat_keys&&l.stat_keys.length)s=String(l.stat_keys[0]).replace(/_/g," ");return s;}function statOf(l,e){var v=l.final_stat;if(v!==undefined&&v!==null&&String(v)!==""){var t=String(v);if(/^\d+(?:\.\d+)?$/.test(t)){var s=mkLbl(l);return "final: "+t+(s?(" "+s):"");}return "final: "+t;}if(l.final_score)return "final: "+String(l.final_score);var r=String((e&&e.reason)||"");if(r&&l.player){var p=String(l.player).replace(/[.*+?^${}()|[\]\\]/g,"\\$&");var m=r.match(new RegExp(p+" finished with ([0-9]+(?:\\.[0-9]+)? [A-Za-z ]+?)(?:,|\\.|;|\\)|\\bbelow\\b|\\bover\\b|\\bunder\\b)","i"));if(m)return "final: "+m[1].replace(/\s+$/,"")+" (official final)";}return "";}function legsHtml(e){var ls=e.legs||[];if(!ls.length)return "";var mu={};ls.forEach(function(l){if(l.matchup)mu[l.matchup]=1;});var multi=Object.keys(mu).length>1;'
    r'return "<ul class=\"hp-legs\">"+ls.map(function(l){var st=String(l.status||"").toLowerCase();var cls=st==="won"?"hit":(st==="lost"?"miss":"open");var mk=cls==="hit"?"\u2713":(cls==="miss"?"\u2717":"\u00b7");'
    r'var txt="<b>"+esc(l.player)+"</b>"+(l.market?(" "+esc(l.market)):"");var _fs=statOf(l,e);if(_fs)txt+=" <span class=\"hp-sub\">\u00b7 "+esc(_fs)+"</span>";if(multi&&l.matchup)txt+=" <span class=\"hp-sub\">\u00b7 "+esc(l.matchup)+"</span>";'
    r'return "<li class=\""+cls+"\"><span class=\"hp-mk\">"+mk+"</span><span>"+txt+"</span></li>";}).join("")+"</ul>";}'
    r'function whyHtml(e,r){var reason=String(e.reason||"");if(!pub(reason))return "";var lbl=r==="won"?"Why it won:":(r==="lost"?"Why it lost:":(r==="void"?"Why void:":"Note:"));return "<p class=\"hp-why\"><b>"+lbl+"</b> "+esc(reason)+"</p>";}'
    r'function recordHtml(e){var ps=[];if(pub(e.placement_note||""))ps.push("<p>"+esc(e.placement_note)+"</p>");var rm=e.removed_label||e.archived_at;if(rm)ps.push("<p>Removed "+esc(rm)+"</p>");if(pub(e.provenance||""))ps.push("<p>Source: "+esc(e.provenance)+"</p>");var lt=(e.legs||[]).map(function(l){return l.time?(String(l.player||"")+(l.market?(" "+String(l.market)):"")+" - "+String(l.time).replace(/^(today|tonight|tomorrow)\s+/i,"")):"";}).filter(function(s){return s;});if(lt.length)ps.push("<p>Original leg times (PT, as archived): "+esc(lt.join(" \u00b7 "))+"</p>");(e.source_urls||[]).forEach(function(u){u=String(u||"");if(u.indexOf("https://")!==0)return;ps.push("<p>Source: <a href=\""+esc(u)+"\" target=\"_blank\" rel=\"noreferrer\">"+esc(u)+"</a></p>");});if(!ps.length)return "";return "<details class=\"hp-record\"><summary>Full record</summary><div>"+ps.join("")+"</div></details>";}'
    r'function entryHtml(e){var r=resOf(e),pl=placedOf(e),sp=sportOf(e);var legs=legsHtml(e);var sub=subOf(e);var det="";'
    r'if(!sub){if(pub(e.detail||""))sub=String(e.detail||"");}else if(pub(e.detail||""))det="<p class=\"hp-detail\">"+esc(e.detail)+"</p>";'
    r'var why=whyHtml(e,r),rec=recordHtml(e);if(!legs&&!det&&!why&&!rec)det="<p class=\"hp-detail\">No further detail archived.</p>";'
    r'var rlbl=r==="other"?(esc(String(e.result||"").toUpperCase())||"ARCHIVED"):r.toUpperCase();'
    r'return "<details class=\"hp-tk\" data-result=\""+r+"\" data-placed=\""+pl[0]+"\" data-sport=\""+sp+"\"><summary>"'
    r'+"<span class=\"hp-sport\">"+(SLBL[sp]||"OTHER")+"</span>"'
    r'+"<span class=\"hp-main\"><strong>"+esc(titleOf(e))+"</strong>"+(sub?("<span>"+esc(sub)+"</span>"):"")+"</span>"'
    r'+"<span class=\"hp-tag"+(pl[0]==="bought"?" hp-tag-bought":"")+"\">"+pl[1]+"</span>"'
    r'+"<span class=\"hp-res "+(r==="other"?"void":r)+"\">"+rlbl+"</span>"+CHEV+"</summary>"'
    r'+"<div class=\"hp-body\">"+legs+det+why+rec+"</div></details>";}'
    r'function buildAll(){var h="",last=null;ALL.forEach(function(e){var d=dayOf(e);if(d!==last){h+="<h3 class=\"hp-date\">"+dayLbl(d)+"</h3>";last=d;}h+=entryHtml(e);});box.innerHTML=h;}'
    r'function matchDom(el){return (FILT==="all"||el.getAttribute("data-result")===FILT)&&(SPORT==="all"||el.getAttribute("data-sport")===SPORT)&&(PLACED==="all"||el.getAttribute("data-placed")===PLACED);}'
    r'function apply(){if(!box.children||!box.children.length)return;var shown=0,total=0,cur=null,curShown=false,any=false;'
    r'Array.prototype.forEach.call(box.children,function(el){if(el.classList&&el.classList.contains("hp-date")){if(cur)cur.hidden=!curShown;cur=el;curShown=false;return;}if(!el.classList||!el.classList.contains("hp-tk"))return;'
    r'var ok=matchDom(el);if(ok)total++;if(ok&&shown>=SHOWN)ok=false;el.hidden=!ok;if(ok){shown++;curShown=true;any=true;}});'
    r'if(cur)cur.hidden=!curShown;if(emptyEl)emptyEl.hidden=any;if(moreBtn)moreBtn.hidden=!(total>shown);}'
    r'function barDraw(){var n={all:ALL.length,won:0,lost:0,void:0};ALL.forEach(function(e){var r=resOf(e);if(n[r]!=null)n[r]++;});'
    r'bar.innerHTML=[["all","All"],["won","Won"],["lost","Lost"],["void","Void"]].map(function(d){return "<button type=\"button\" class=\"hp-chip\" aria-pressed=\""+(FILT===d[0]?"true":"false")+"\" data-result=\""+d[0]+"\">"+d[1]+" <span class=\"hp-n\">"+n[d[0]]+"</span></button>";}).join("");'
    r'Array.prototype.forEach.call(bar.querySelectorAll(".hp-chip"),function(c){c.addEventListener("click",function(){FILT=c.getAttribute("data-result");SHOWN=PAGE;barDraw();apply();});});}'
    r'function sportOpts(){if(!sportSel)return;var seen={};ALL.forEach(function(e){seen[sportOf(e)]=1;});var h="<option value=\"all\">All sports</option>";SORD.forEach(function(s){if(seen[s])h+="<option value=\""+s+"\">"+SLBL[s]+"</option>";});sportSel.innerHTML=h;}'
    r'if(sportSel)sportSel.addEventListener("change",function(){SPORT=sportSel.value;SHOWN=PAGE;apply();});'
    r'if(placedSel)placedSel.addEventListener("change",function(){PLACED=placedSel.value;SHOWN=PAGE;apply();});'
    r'if(moreBtn)moreBtn.addEventListener("click",function(){SHOWN+=PAGE;apply();});'
    r'fetch("slates/past_tickets.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){ALL=((j&&j.entries)||[]).slice().sort(function(a,b){var x=dayOf(a),y=dayOf(b);return x<y?1:(x>y?-1:0);});box.rpArchiveEntries=ALL;buildAll();barDraw();sportOpts();apply();}).catch(function(){box.innerHTML="<div class=\"hp-detail\">Archive unavailable right now.</div>";});'
    r'})();</script>')
    # Nov 8 NFL redesign: the NFL tab is a full page (picks day-state, futures, slate, Wooder ideas),
    # so it always shows - the old synthetic "hide until a dated ideas file" gate is retired.
    _tabs_html=''.join('<a class="tab" data-tab="'+t['key']+'" href="#'+t['key']+'">'+html.escape(t['label'])+'</a>' for t in RP_TABS)
    _home_pick_tabs={_tab_of_lg(p.get('espn_league',''))[0] for p in man['picks']}
    # Dated league pick modules loaded by active-day.js (e.g. nba-dec10.js): when the module's
    # date is today (PT) and it carries cards, those ARE today's picks for that league tab.
    # Home then says "Today's Rix Picks" and shows the same league panel under it
    # (data-home-league="1"), exactly like official card picks. Missing/stale/empty module =
    # the honest "Picks Incoming" off-day state below, unchanged.
    _dated_home=set()
    try:
        _adj=open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])),'active-day.js')).read()
        for _mmod in re.finditer(r'src="([a-z0-9-]+)\.js\?v=',_adj):
            _mfile=os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])),_mmod.group(1)+'.js')
            if not os.path.exists(_mfile): continue
            _msrc=open(_mfile).read(4000)
            if not re.search(r'"date":\s*"'+re.escape(_pt_today())+r'"',_msrc): continue
            if not re.search(r'"cards":\s*\[\s*\{',_msrc): continue
            _msp=re.search(r'"sport":\s*"([^"]+)"',_msrc)
            _mk=_LG_TOK.get(_msp.group(1).strip().lower()) if _msp else None
            if not _mk: _mk=_LG_TOK.get(_mmod.group(1).split('-')[0])
            if _mk: _dated_home.add(_mk)
    except Exception as _e:
        _LG_NOTES.append('dated-module scan failed (%s)'%_e)
    if _dated_home:
        _home_pick_tabs |= _dated_home
        _LG_NOTES.append('Home shows dated-module picks for '+', '.join(sorted(_dated_home)))
        # The dated module's cards ARE today's picks: the date block must say today (PT),
        # or the client-side stale-card check (data-date < PT today) flips the headline
        # back to "Picks Incoming" and hides the Home panel.
        _RPDATE_ISO=_pt_today()
        try:
            _d0=__import__('datetime').date.fromisoformat(_RPDATE_ISO)
            man['date_label']=_d0.strftime('%A, %B ')+str(_d0.day)
        except Exception:
            pass
    for _k in [t['key'] for t in RP_TABS if t['key'] in _home_pick_tabs]:
        _LG_SHARE_HEAD=_LG_SHARE_HEAD.replace('</style>','body.tab-home #st-%s[data-home-league="1"]::before{content:"%s"}</style>'%(_k,_LG_LBL[_k]),1)
    # The builder's zero-card defense stores its honest empty row under 'other'.
    # Render that row (including Yesterday) on Home. Any genuinely league-less picks
    # also live here; no 'Other' navigation or made-up league label is emitted.
    _home_misc=''.join(_panels.get('other') or [])
    if _dated_home and 'rp-empty' in _home_misc:
        # the official feed has no cards today; the dated-module cards ARE today's picks, so the
        # "No picks today" slate would contradict the "Today's Rix Picks" headline above them
        _home_misc=''
    _navu=(f'<span>Units <b id="rpNavU">{html.escape(man["units_pl"])}</b></span>' if man.get('units_pl') else '')
    _REC_CLUSTER='<button type="button" class="rec" id="rpNavRec" aria-haspopup="true" aria-expanded="false" aria-controls="rpRecPop" aria-label="View overall record"><span>Record <b><span id="rpNavRecW">'+html.escape(str(_rw))+'</span>-<span id="rpNavRecL">'+html.escape(str(_rl))+'</span></b></span>'+_navpct+_navu+'</button>'+_recpop_html
    _home_headline='Today&rsquo;s Rix Picks' if _home_pick_tabs else 'Picks Incoming'
    _offday=('<div class="rp-offday" id="rpOffDay">'
      '<div class="card rp-off-main"><div><h2>No cards today</h2><p>'+html.escape(str(man.get('status_note') or 'Cards only go up when the games pass our system. When they do, they land here on game day.'))+'</p></div>'
      '<div class="rp-off-facts"><div><span>Yesterday</span><strong>'+html.escape(str((_hy or man.get('yesterday')) or 'No official picks'))+'</strong></div>'
      '<div><span>Next slate on the board</span><strong id="rpOffNext">Checking the board&hellip;</strong></div></div></div>'
      '<div class="rp-wait"><p>While you wait</p>'
      '<a href="#wooder"><strong>Wooder Ice live parlay</strong><span id="rpWaitWooder">Live ticket tracking</span></a>'
      '<a href="futures.html?v={build_sha}"><strong>Futures tracker</strong><span id="rpWaitFut">Season-long picks, tracked live</span></a>'
      '<a href="#rpHomeWin"><strong>Recent winners</strong><span>See verified winners</span></a></div></div>')
    _panels_html=('<div class="state" id="st-home"><section class="rp-today">'
      '<div class="rp-today-head"><div><div class="rpdate" data-date="'+html.escape(_RPDATE_ISO)+'">'+html.escape(man['date_label'])+'</div>'
      '<h1 id="rp-today-h">'+_home_headline+'</h1></div></div>'
      '<div class="rp-stats">'+_REC_CLUSTER+'</div>'
      +_offday+'</section>'+_home_misc+'</div>\n')


    # --- Dingers Only (main 9:33 contract): Wooder Ice MLB daily HR picks, MLB tab ONLY.
    # Client-hydrated from slates/wooder_dingers.json; hides on missing/empty/wrong-date file,
    # drops invalid picks/links silently, never renders invented prices. Contract-pinned venue map.
    # Contract venues (KAL/POLY/DKP) accept "cents" or "american"; sportsbook venues take
    # "american" ONLY (native book odds - a sportsbook line can never be derived from a
    # contract quote). Both present on one link = REJECT the link. No price field = chip
    # renders without a price (allowed, pinned).
    _DING_VENUES={'KAL':('kalshi.com','#e6f9f3','#0a7c5c',1),'POLY':('polymarket.com','#e8f3fc','#1a6db0',1),
     'DK':('sportsbook.draftkings.com','#0b0e11','#53d337',0),'DKP':('predictions.draftkings.com','#0b1a0e','#9be25f',1),
     'FD':('sportsbook.fanduel.com','#e7f3ff','#0e6fd0',0),'MGM':('betmgm.com','#f5f0e4','#7a6226',0),
     'BR':('betrivers.com','#e3f5fc','#0278a6',0),'HR':('hardrock.bet','#faf3dd','#8a6d1a',0),
     'TSB':('thescore.bet','#0d1b2e','#4d94ff',0),'B365':('bet365.com','#f0f6f0','#1c6e3c',0),'FAN':('sportsbook.fanatics.com','#f3f3f3','#111',0)}
    mlb_entry=(
    r'<div class="rpsec" style="margin-top:22px">'
    r'<div class="sect">Wooder Ice<span style="display:inline-block;background:#0b6e5f;color:#fff;border-radius:8px;font-size:10px;font-weight:700;letter-spacing:.06em;padding:1px 7px;margin-left:8px;vertical-align:2px">GUEST</span></div>'
    r'<div style="border:1px solid rgba(11,110,95,.45);border-radius:12px;padding:11px 12px">'
    r'<div class="lghead" style="margin-top:0">Dingers Only &#128293;</div>'
    r'<div id="rpDing"></div>'
    r'</div>'
    r'</div>'
    r'<script>(function(){'
    r'var box=document.getElementById("rpDing");if(!box)return;'
    r'var VEN={};'
    r'function esc(s){var M={"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"};return String(s==null?"":s).replace(/[&<>"]/g,function(c){return M[c];});}'
    r'function c2ml(c){c=+c;return c>=50?-Math.round(c/(100-c)*100):Math.round((100-c)/c*100);}'
    # C-2.3: ptDate() is the Pacific date or '' - never the viewer's own date; an empty date hides the module
    r'function ptDate(){try{var s=new Date().toLocaleDateString("en-CA",{timeZone:"America/Los_Angeles"});return /^\d{4}-\d{2}-\d{2}$/.test(s)?s:"";}catch(e){return "";}}'
    # swarm 9:49: third parent from #rpDing is .state#st-mlb (whole panel incl. official picks).
    # Hide ONLY the enclosing Wooder guest module (margin-top wrapper = two parents up).
    r'function hide(){box.parentNode.parentNode.style.display="none";}'
r"""function dot(c){return "<span style=\"display:inline-block;width:7px;height:7px;border-radius:50%;background:"+c+";margin-right:6px;vertical-align:1px\"></span>";}"""
r"""function ab2(m){var N={CWS:"CHW"};var p=String(m||"").toUpperCase().split(" AT ");if(p.length!==2)return null;var a=p[0].trim(),b=p[1].trim();return [N[a]||a,N[b]||b];}"""
r"""function hrOf(sj,name){try{var tms=(sj.boxscore&&sj.boxscore.players)||[];for(var t=0;t<tms.length;t++){var sts=tms[t].statistics||[];for(var q=0;q<sts.length;q++){var keys=sts[q].keys||[];if(keys.indexOf("atBats")<0)continue;var hi=keys.indexOf("homeRuns");if(hi<0)hi=keys.indexOf("HR");if(hi<0)continue;var aths=sts[q].athletes||[];for(var a=0;a<aths.length;a++){if((((aths[a].athlete||{}).displayName)||"").toLowerCase()===String(name||"").toLowerCase()){var v=parseInt((aths[a].stats||[])[hi],10);return isNaN(v)?0:v;}}}}}catch(e){}return null;}"""
r"""function tS(count,state,det){if(count==null&&(state==="in"||state==="post"))return dot("#8a8f98")+"<span style=\"color:#8a8f98\">Unavailable</span>";var cur=count;var got=(count!=null&&count>0);var txt=got?("HR"+(cur>1?(" x"+cur):"")):"No HR yet";var badge=got?("<span style=\"background:#0b3d2e;color:#8ff0c8;font-weight:700;font-size:11px;border-radius:6px;padding:1px 6px\">"+cur+" of 1 HR - CASHED</span>"):null;if(state==="post")return got?(dot("#0b6e5f")+badge+"<span style=\"color:#8a8f98\"> &middot; Final</span>"):(dot("#8a8f98")+"<span style=\"color:#8a8f98\">No HR &middot; Final</span>");if(got)return dot("#0b6e5f")+badge;var dly=/delay|postpon|suspend/i.test(det||"");if(state==="in")return dly?(dot("#e8a13d")+"<span style=\"color:#b07708\">"+txt+" &middot; Delayed</span>"):(dot("#e8a13d")+"<span style=\"color:#b07708\">"+txt+"</span>");if(dly)return dot("#8a8f98")+"<span style=\"color:#8a8f98\">Delayed</span>";return "";}"""
r"""function updDing(){fetch("https://site.api.espn.com/apis/site/v2/sports/baseball/mlb/scoreboard?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(sb){var gm={};(sb.events||[]).forEach(function(ev){var cmp=(ev.competitions||[])[0]||{};var st=(cmp.status&&cmp.status.type)||{};var home=null,away=null;(cmp.competitors||[]).forEach(function(c){var o={ab:((c.team||{}).abbreviation||"").toUpperCase()};if(c.homeAway==="home")home=o;else away=o;});if(home&&away)gm[away.ab+"@"+home.ab]={state:st.state||"",eid:ev.id,det:(st.detail||st.shortDetail||"")};});var seen={};Array.prototype.forEach.call(document.querySelectorAll(".rpdingtrk"),function(el){var pr=ab2(el.getAttribute("data-m"));var g=pr?gm[pr[0]+"@"+pr[1]]:null;if(!g){el.innerHTML="";return;}el.__st=g.state;el.__det=g.det;if(g.eid&&g.state!=="pre"){(seen[g.eid]=seen[g.eid]||[]).push(el);}else{el.innerHTML=tS(null,g.state,g.det);}});Object.keys(seen).forEach(function(eid){fetch("https://site.api.espn.com/apis/site/v2/sports/baseball/mlb/summary?event="+eid+"&cb="+Date.now(),{cache:"no-store"}).then(function(r){return r.ok?r.json():null;}).then(function(sj){if(!sj)return;seen[eid].forEach(function(el){el.innerHTML=tS(hrOf(sj,el.getAttribute("data-p")),el.__st,el.__det);});}).catch(function(){});});}).catch(function(){});}"""
r"""function startDing(){updDing();setInterval(updDing,30000);}"""
r'fetch("slates/wooder_dingers.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){'
    r'var ps=(j&&j.picks)||[];'
    r'var td=ptDate();if(!ps.length||!td||(j.date||"")!==td){hide();return;}'
    r'var h="";'
    r'ps.slice(0,10).forEach(function(pk,i){'
    r'if(!pk.player||!pk.team||!pk.matchup||!pk.time||!pk.market)return;'
    r'var chips="";'
    r'(pk.links||[]).forEach(function(l){'
    r'var v=VEN[l.venue];if(!v)return;'
    r'if(l.url!=null&&l.url.indexOf(v[0])===-1)return;'
    r'if(l.american!=null&&l.cents!=null)return;'
    r'var pr="";'
    r'if(l.american!=null)pr=String(l.american);'
    r'else if(l.cents!=null){if(!v[3])return;if(typeof l.cents==="number"&&l.cents>0&&l.cents<100)pr=(c2ml(l.cents)>0?"+":"")+c2ml(l.cents);}'
    # 9:43 owner rule: exact market page or NOTHING - url:null renders an unlinked chip (venue label only), never a wrong-target link.
    r'var st="background:"+v[1]+";border-color:"+v[1]+";color:"+v[2]+";font-size:11px;padding:2px 10px";'
    r'chips+=l.url?(" <a class=\"chip\" style=\""+st+"\" href=\""+esc(l.url)+"\" target=\"_blank\" rel=\"noreferrer\">"+esc(l.venue)+(pr?" "+esc(pr):"")+"</a>"):(" <span class=\"chip\" style=\""+st+"\">"+esc(l.venue)+(pr?" "+esc(pr):"")+"</span>");});'
    r'h+="<div class=\"rpnpick\"><div style=\"display:flex;justify-content:space-between;align-items:baseline\"><b>"+(i+1)+". "+esc(pk.player)+"</b><span style=\"color:#8a8f98;font-size:12px\">"+esc(pk.market)+"</span></div>"'
    r'+"<div style=\"font-size:12px;color:#8a8f98;margin-top:2px\">"+esc(pk.matchup)+" &middot; "+esc(pk.time)+"</div><div class=\"rpdingtrk\" data-p=\""+esc(pk.player)+"\" data-m=\""+esc(pk.matchup)+"\" style=\"margin-top:3px;font-size:12px\"></div>"'
    r'+"<div style=\"margin-top:4px\">"+chips+"</div>"+(pk.price_note&&chips?"<div style=\"font-size:11px;color:#8a8f98;margin-top:4px;line-height:1.4\">"+esc(pk.price_note)+"</div>":"")+"</div>";});'
    r'if(!h){hide();return;}'
    r'box.innerHTML=h;startDing();try{window.rpLg.markKind(box.parentNode.parentNode,"mlb");}catch(e){}'
    r'}).catch(hide);'
    r'})();</script>')
    mlb_entry=mlb_entry.replace('var VEN={};','var VEN='+json.dumps({k:[v[0],v[1],v[2],v[3]] for k,v in _DING_VENUES.items()},separators=(',',':'))+';')

    # NFL ideas (Oct 5): client-hydrated from slates/nfl_ideas.json, same pattern and venue map as Dingers Only.
    # Contract venues only (KAL/DKP), cents -> American by conversion, never an invented price, never a combo
    # price. Hides (and keeps the tab hidden) on a missing, empty or wrong-date file. Not-placed ideas, no wagers.
    nfl_ideas_entry=(
    r'<div style="margin-top:6px">'
    r'<div class="sect" style="margin-top:2px">PICKS FROM RIX</div>'
    r'<div id="rpNflIdeas"></div>'
    r'<div style="font-size:11px;color:#8a8f98;margin-top:10px;line-height:1.45">Prices are per leg from the venue named, as of the time shown, converted from cents to American. No combined price is quoted.</div>'
    r'</div>'
    r'<script>(function(){'
    r'var box=document.getElementById("rpNflIdeas"),tab=document.getElementById("rpNflTab");if(!box)return;'
    r'var VEN={};'
    r'function esc(s){var M={"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"};return String(s==null?"":s).replace(/[&<>"]/g,function(c){return M[c];});}'
    r'function c2ml(c){c=+c;return c>=50?-Math.round(c/(100-c)*100):Math.round((100-c)/c*100);}'
    # C-2.3: ptDate() is the Pacific date or '' - never the viewer's own date; an empty date hides the module
    r'function ptDate(){try{var s=new Date().toLocaleDateString("en-CA",{timeZone:"America/Los_Angeles"});return /^\d{4}-\d{2}-\d{2}$/.test(s)?s:"";}catch(e){return "";}}'
    r'function none(){box.innerHTML="<div class=\"sub\">No NFL ideas today.</div>";}'
    r'fetch("slates/nfl_ideas.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){'
    r'var cs=(j&&j.cards)||[],td=ptDate();if(!cs.length||!td||(j.date||"")!==td){none();return;}'
    r'var h="";'
    r'cs.slice(0,10).forEach(function(cd){'
    r'if(!cd.title||!(cd.legs||[]).length)return;'
    r'var lh="";'
    r'cd.legs.slice(0,12).forEach(function(lg){'
    r'if(!lg.player||!lg.market)return;'
    r'var chips="";'
    r'(lg.links||[]).forEach(function(l){var v=VEN[l.venue];if(!v||l.cents==null||!v[3])return;var c=+l.cents;if(!(c>0&&c<100))return;'
    r'var ml=c2ml(c);var st="background:"+v[1]+";border-color:"+v[1]+";color:"+v[2]+";font-size:11px;padding:2px 10px";'
    r'chips+=" <span class=\"chip\" style=\""+st+"\">"+esc(l.venue)+" "+(ml>0?"+":"")+ml+"</span>";});'
    r'var un=(lg.unlisted||[]).length?"<span style=\"color:#8a8f98;font-size:11px;margin-left:6px\">Not listed on "+esc(lg.unlisted.join(", "))+"</span>":"";'
    r'lh+="<div style=\"padding:6px 0;border-top:1px solid rgba(127,127,127,.18)\"><div style=\"display:flex;justify-content:space-between;align-items:baseline\"><b>"+esc(lg.player)+"</b><span style=\"color:#8a8f98;font-size:12px\">"+esc(lg.market)+"</span></div>"'
    r'+(lg.note?"<div style=\"font-size:11px;color:#8a8f98;margin-top:2px\">"+esc(lg.note)+"</div>":"")+"<div style=\"margin-top:4px\">"+chips+un+"</div></div>";});'
    r'if(!lh)return;'
    r'h+="<div class=\"rpnpick\" style=\"border:1px solid rgba(11,110,95,.45);border-radius:12px;padding:11px 12px;margin-top:10px\"><div style=\"display:flex;justify-content:space-between;align-items:baseline\"><b>"+esc(cd.title)+"</b></div>"'
    r'+"<div style=\"font-size:12px;color:#8a8f98;margin-top:2px\">"+esc(cd.matchup||"")+(cd.time?" &middot; "+esc(cd.time):"")+"</div>"+lh'
    r'+(cd.asof?"<div style=\"font-size:11px;color:#8a8f98;margin-top:6px;line-height:1.4\">"+esc(cd.asof)+"</div>":"")'
    r'+(cd.assumptions?"<div style=\"font-size:11px;color:#8a8f98;margin-top:4px;line-height:1.4\">"+esc(cd.assumptions)+"</div>":"")+"</div>";});'
    r'if(!h){none();return;}'
    r'box.innerHTML=h;if(tab)tab.style.display="";'
    r'}).catch(none);'
    r'})();</script>')
    nfl_ideas_entry=nfl_ideas_entry.replace('var VEN={};','var VEN='+json.dumps({k:[v[0],v[1],v[2],v[3]] for k,v in _DING_VENUES.items()},separators=(',',':'))+';')

    # --- NFL tab redesign (Wooder Ice redesign Nov 8): pagehead + picks day-state + live futures table
    # + weekly slate (replaces the aside on #nfl) + Wooder Ice top-5 receiving-yards ideas.
    # All client-hydrated from futures.json / ESPN scoreboard / wooder_combos.json + nfl_rec_yards.json;
    # nothing invented, truthful Unavailable when a source lacks a value.
    _nfl_head=(
    r'<section class="nx-head"><p class="nx-date" id="rpNflDate"></p><h1>NFL</h1>'
    r'<p class="nx-sub">Rix&rsquo;s NFL cards, season futures and this week&rsquo;s slate.</p></section>'
    r'<script>(function(){var el=document.getElementById("rpNflDate");if(!el)return;'
    r'el.textContent=new Date().toLocaleDateString("en-US",{timeZone:"America/Los_Angeles",weekday:"long",month:"long",day:"numeric"});})();</script>')
    _nfl_offday=(
    r'<div class="nx-card nx-offday"><div><h3>No NFL card today</h3>'
    r'<p>NFL cards post on game day when the games pass our system.</p></div>'
    r'<div class="nx-next"><span>First kickoff</span><strong id="rpNflNext">Checking the board&hellip;</strong></div></div>')
    _nfl_futmod=(
    r'<section class="nx-section" aria-labelledby="nxFutH"><div class="nx-shead"><h2 id="nxFutH">Futures</h2><a href="futures.html?v={build_sha}">Full futures tracker</a></div>'
    r'<div class="nx-card nx-twrap"><table class="nx-fut"><thead><tr><th scope="col">Pick</th><th scope="col" class="num">Units</th><th scope="col" class="num">Entry</th><th scope="col" class="num">Now</th><th scope="col" class="num">Since entry</th></tr></thead><tbody id="rpNflFutBody"></tbody></table></div>'
    r'<p class="nx-fine" id="rpNflFutFine"></p></section>'
    r'<script>(function(){'
    r'var tb=document.getElementById("rpNflFutBody"),fine=document.getElementById("rpNflFutFine");if(!tb)return;'
    r'function esc(s){var M={"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"};return String(s==null?"":s).replace(/[&<>"]/g,function(c){return M[c];});}'
    r'function c2ml(c){c=+c;return c>=50?-Math.round(c/(100-c)*100):Math.round((100-c)/c*100);}'
    r'function fmtML(n){return (n<0?"\u2212":"+")+Math.abs(n);}'
    r'function impAm(s){var m=String(s||"").match(/^([+-])(\d+)$/);if(!m)return null;var o=+m[2];return m[1]==="+"?100/(o+100):o/(o+100);}'
    r'fetch("futures.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){'
    r'var fs=(Array.isArray(j)?j:((j&&j.futures)||[])).filter(function(f){return f&&typeof f==="object"&&!f.settlement&&String(f.league||"").toUpperCase()==="NFL";});'
    r'if(!fs.length){tb.innerHTML="<tr><td colspan=\"5\">No open NFL futures.</td></tr>";return;}'
    r'var latest=0;'
    r'tb.innerHTML=fs.map(function(f){'
    r'var kq=f.kalshi_quote||{},pm=f.polymarket_com||{};var now="",src="",imp=null,t;'
    r'if(kq.status==="active"&&typeof kq.ask_c==="number"&&kq.ask_c>0&&kq.ask_c<100){now=fmtML(c2ml(kq.ask_c));src="Kalshi ask";imp=kq.ask_c;t=Date.parse(kq.quoted_at||"");if(t>latest)latest=t;}'
    r'else if(typeof pm.cents==="number"&&pm.cents>0&&pm.cents<100){now=fmtML(c2ml(pm.cents));src="Polymarket";imp=pm.cents;t=Date.parse(pm.quoted_at||"");if(t>latest)latest=t;}'
    r'var e=impAm(f.odds);var mv="";'
    r'if(e!=null&&imp!=null){var up=imp>e*100;mv="<span class=\"nx-move "+(up?"up":"down")+"\">"+(up?"\u25b2":"\u25bc")+" "+(e*100).toFixed(1)+"% \u2192 "+imp.toFixed(1)+"%</span>";}'
    r'return "<tr><td><span class=\"nx-team\"><strong>"+esc(f.team)+"</strong><span>"+esc(f.market)+(f.note?" \u00b7 "+esc(f.note):"")+"</span></span></td>"'
    r'+"<td class=\"num\">"+(f.units!=null?esc(String(f.units))+"u":"")+"</td>"'
    r'+"<td class=\"num\">"+esc(String(f.odds||""))+"</td>"'
    r'+"<td class=\"num\">"+(now?("<span class=\"nx-livep\"><strong>"+now+"</strong><span>"+src+"</span></span>"):"<span class=\"nx-mut\">Unavailable</span>")+"</td>"'
    r'+"<td class=\"num\">"+(mv||"<span class=\"nx-mut\">&mdash;</span>")+"</td></tr>";}).join("");'
    r'if(fine)fine.textContent="Entry is the price we carded. Now is the current market price from the source shown; percentages are implied probability. Prices are per leg, converted from cents to American"+(latest?(", as of "+new Date(latest).toLocaleString("en-US",{timeZone:"America/Los_Angeles",month:"short",day:"numeric",hour:"numeric",minute:"2-digit"})+" PT"):"")+". Not live or executable quotes.";'
    r'}).catch(function(){tb.innerHTML="<tr><td colspan=\"5\">Futures unavailable right now.</td></tr>";});'
    r'})();</script>')
    _nfl_slate=(
    r'<section class="nx-section" aria-labelledby="nxSlateH"><div class="nx-shead"><h2 id="nxSlateH">This week&rsquo;s slate</h2><span>All times PT</span></div>'
    r'<div id="rpNflSlate"><p class="nx-fine">Checking the board&hellip;</p></div></section>'
    r'<script>(function(){'
    r'var box=document.getElementById("rpNflSlate");if(!box)return;'
    r'function esc(s){var M={"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"};return String(s==null?"":s).replace(/[&<>"]/g,function(c){return M[c];});}'
    r'function ptParts(d){var p={};new Intl.DateTimeFormat("en-US",{timeZone:"America/Los_Angeles",weekday:"long",month:"short",day:"numeric",hour:"numeric",minute:"2-digit"}).formatToParts(d).forEach(function(x){p[x.type]=x.value;});return p;}'
    r'fetch("https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(sb){'
    r'var days={},order=[],first=null;'
    r'((sb&&sb.events)||[]).forEach(function(ev){var c=(ev.competitions||[])[0]||{};var d=new Date(ev.date||c.date);if(isNaN(d.getTime()))return;'
    r'var aw="",hm="";(c.competitors||[]).forEach(function(x){var ab=(x.team||{}).abbreviation||"";if(x.homeAway==="home")hm=ab;else aw=ab;});if(!aw||!hm)return;'
    r'var st=((c.status||{}).type||{}).state||"";var p=ptParts(d);var key=p.weekday+", "+p.month+" "+p.day;'
    r'if(!days[key]){days[key]=[];order.push({key:key,d:d});}days[key].push({d:d,mt:aw+" @ "+hm,st:st,tm:p.hour+":"+p.minute+" "+(p.dayPeriod||"")});'
    r'if(st==="pre"&&(!first||d<first.d))first={d:d,mt:aw+" @ "+hm,tm:p.hour+":"+p.minute+" "+(p.dayPeriod||"")};});'
    r'order.sort(function(a,b){return a.d-b.d;});'
    r'box.innerHTML=order.map(function(g){var rows=days[g.key].sort(function(a,b){return a.d-b.d;}).map(function(x){var tm=x.st==="pre"?x.tm:(x.st==="in"?"Live":"Final");return "<li class=\"nx-game\"><span class=\"nx-match\">"+esc(x.mt)+"</span><span class=\"nx-time\">"+esc(tm)+"</span></li>";}).join("");return "<p class=\"nx-day\">"+esc(g.key)+"</p><ul class=\"nx-list\">"+rows+"</ul>";}).join("")||"<p class=\"nx-fine\">No NFL games on the board this week.</p>";'
    r'var nx=document.getElementById("rpNflNext");if(nx)nx.textContent=first?(first.mt+" \u00b7 "+first.tm+" PT"):"No remaining games this week";'
    r'}).catch(function(){box.innerHTML="<p class=\"nx-fine\">Slate unavailable right now.</p>";});'
    r'})();</script>')
    _nfl_wi=(
    r'<section class="nx-section" id="rpNflWiSec" aria-labelledby="nxWiH"><div class="nx-shead"><h2 id="nxWiH">Wooder Ice ideas</h2><a href="#wooder" id="rpNflWiAll">See all</a></div>'
    r'<p class="nx-fine" id="rpNflWiSub"></p><ul class="nx-list" id="rpNflWi"></ul></section>'
    r'<script>(function(){'
    r'var sec=document.getElementById("rpNflWiSec"),ul=document.getElementById("rpNflWi");if(!sec||!ul)return;'
    r'function esc(s){var M={"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"};return String(s==null?"":s).replace(/[&<>"]/g,function(c){return M[c];});}'
    r'function pj(u){return fetch(u+"?cb="+Date.now(),{cache:"no-store"}).then(function(r){return r.ok?r.json():null;}).catch(function(){return null;});}'
    r'Promise.all([pj("slates/wooder_combos.json"),pj("slates/nfl_rec_yards.json")]).then(function(a){'
    r'var j=a[0],YD=a[1];var cs=((j&&j.combos)||[]).filter(function(c){return c&&c.futures===true;});'
    r'var rows=[];var ydOk=YD&&YD.players&&YD.fetched_at&&(Date.now()-Date.parse(YD.fetched_at)<172800000);'
    r'cs.forEach(function(c){(c.legs||[]).forEach(function(l){if(!l||!l.player)return;'
    r'var p=ydOk&&YD.players[l.player];var y=p&&p.yards;var tg=(typeof l.yds==="number"&&l.yds>0)?l.yds:null;'
    r'var ok=(typeof y==="number"&&isFinite(y)&&y>=0&&tg!=null);'
    r'rows.push({player:l.player,market:l.market||"",price:l.kalshi||"",ok:ok,y:y,tg:tg,pct:ok?Math.min(100,y/tg*100):-1});});});'
    r'if(!rows.length){sec.style.display="none";return;}'
    r'rows.sort(function(x,b){return b.pct-x.pct;});'
    r'var all=rows.length;'
    r'ul.innerHTML=rows.slice(0,5).map(function(l){'
    r'return "<li class=\"nx-idea\"><span class=\"nx-name\"><strong>"+esc(l.player)+"</strong><span>"+esc(l.market)+(l.price?" \u00b7 "+esc(l.price):"")+"</span></span>"'
    r'+"<span class=\"nx-bar"+(l.pct>=90?" close":"")+"\" style=\"--pct:"+(l.pct>0?Math.round(l.pct):0)+"%\" aria-hidden=\"true\"></span>"'
    r'+"<span class=\"nx-prog\">"+(l.ok?(l.y+" / "+l.tg):"Unavailable")+"</span></li>";}).join("");'
    r'var la=document.getElementById("rpNflWiAll");if(la)la.textContent="See all "+all;'
    r'var sb=document.getElementById("rpNflWiSub");if(sb)sb.textContent="Receiving-yards futures, not bought. "+((YD&&YD.fetched_at)?("ESPN season totals as of "+new Date(Date.parse(YD.fetched_at)).toLocaleString("en-US",{timeZone:"America/Los_Angeles",month:"short",day:"numeric"})+"."):"ESPN season totals unavailable.");'
    r'}).catch(function(){sec.style.display="none";});'
    r'})();</script>')
    # ideas hydrate flips the picks section to game day when it renders real cards (NFL box only,
    # never the Wooder batch twin of this module).
    nfl_ideas_entry=nfl_ideas_entry.replace('box.innerHTML=h;if(tab)tab.style.display="";',
      'box.innerHTML=h;if(tab)tab.style.display="";var pk=document.getElementById("rpNflPicks");if(pk&&box.id==="rpNflIdeas")pk.setAttribute("data-day","game");')

    # Wooder Ice batch tickets (Oct 5): additive panel under the Wooder Ice tab, same hydration, venue map and
    # cents->American conversion as the NFL ideas panel; reads slates/wooder_batch.json; hides on a missing,
    # empty or wrong-date file. Per leg only, no combined price. Never touches wooder_dingers.json.
    wooder_batch_entry=nfl_ideas_entry
    if wooder_batch_entry.startswith('<style>'): wooder_batch_entry=wooder_batch_entry[wooder_batch_entry.index('</style>')+8:]
    wooder_batch_entry=(wooder_batch_entry.replace('PICKS FROM RIX','Wooder Ice tickets').replace('rpNflIdeas','rpBatchIdeas').replace('rpNflTab','rpBatchTab')
      .replace('slates/nfl_ideas.json','slates/wooder_batch.json').replace('<div class=\\"sub\\">No NFL ideas today.</div>','')
      .replace(r'<div class=\"rpnpick\" style=', r'<div class=\"rpnpick\" id=\"tk-"+esc(cd.id||"")+"\""+(G("attr",cd)||"")+" style=')
      .replace('<div style="margin-top:6px">','<div class="rpsec" style="margin-top:6px">',1).replace('<div id="rpBatchIdeas"></div>','<div id="rpBatchIdeas" class="rpbox"></div>')
      .replace('function none(){','function G(f,a,b){try{return window.rpLg[f](a,b);}catch(e){return null;}}function none(){',1))
    wooder_batch_entry=wooder_batch_entry.replace('<div style="font-size:11px;color:#8a8f98;margin-top:10px;line-height:1.45">Prices are per leg from the venue named, as of the time shown, converted from cents to American. No combined price is quoted.</div>','')
    assert 'rpBatchIdeas' in wooder_batch_entry and 'tk-' in wooder_batch_entry and 'wooder_batch.json' in wooder_batch_entry
    assert 'class="rpsec"' in wooder_batch_entry and 'class="rpbox"' in wooder_batch_entry and 'G("attr",cd)' in wooder_batch_entry and 'function G(' in wooder_batch_entry
    wooder_batch_entry=wooder_batch_entry.replace('<div class="rpsec" style="margin-top:6px">','<div class="rpsec wi-section" data-filter="extras" style="margin-top:6px">',1)
    for t in RP_TABS:
        if t['key']=='home': continue  # home projects the canonical league panels below
        _prows=''.join(_panels.get(t['key']) or [])
        if t['key']=='trinity':
            _panels_html+='<div class="state" id="st-trinity">'+trinity_entry()+'</div>\n'
            continue
        if t['key']=='nfl':
            _body=(_nfl_head+'<section class="nx-section nx-picks" id="rpNflPicks" data-day="'+('game' if _prows.strip() else 'off')+'" aria-labelledby="nxPicksH"><div class="nx-shead"><h2 id="nxPicksH">Rix&rsquo;s picks</h2></div>'+_nfl_offday+'<div class="nx-gameday">'+_prows+'</div></section>'+_nfl_futmod+'<div class="nx-grid2">'+_nfl_slate+_nfl_wi+'</div>')
        else:
            _body=(((nfl_entry+wooder_batch_entry) if t['key']=='wooder' else (past_entry if t['key']=='past' else (_prows if t['key']=='mlb' else ((_prows+wnba_entry) if t['key']=='wnba' else _prows)))))
            _body=_ystr_for(t['key'])+_body+_lg_fut_html(t['key'])
        if not _body.strip():
            # a league tab opened by another source's picks says only what is true of the card
            _body='<div class="pick rp-empty"><div class="pick-head"><span class="name">'+('No card picks today' if t['key'] in _LG_SRC_ONLY else 'No picks today')+'</span></div></div>'
        elif _prows.strip() and t['key']!='nfl':
            _body='<div class="sect" style="margin-top:2px">Today&rsquo;s picks</div>'+_body
        _home_lg=t['key'] in _home_pick_tabs
        _home_attr=' data-home-league="1"' if _home_lg else ''
        _panels_html+='<div class="state" id="st-'+t['key']+'"'+_home_attr+'>'+_body+'</div>\n'
    _panels_html+=_dingers_home_panel(_home_pick_tabs,mlb_entry)
    _pids=re.findall(r'<div class="state[^"]*" id="([^"]+)"',_panels_html)
    assert len(_pids)==len(set(_pids)), 'LEAGUE TABS: two panels share an id (%s)'%','.join(_pids)
    _SHELL=('<section id="rpIntro" aria-label="welcome"><div class="wm"><span class="rx">&rsquo;</span><span>R</span><span>i</span><span>x</span><span>P</span><span>i</span><span>c</span><span>k</span><span>s</span></div><div class="scrolldn">Scroll</div></section>\n'
    '<nav class="rpnav"><a class="logo" href="index.html"><em>&rsquo;</em>RixPicks</a><button id="burger" aria-label="menu"><span></span><span></span><span></span></button><div class="tabs">'+_tabs_html+'</div>'+'<div class="tickbar" id="rpTickBar"><div class="ticktrack" id="rpTickTrack"></div></div>''</nav>\n'+_system_notice_html+'\n'
    '<div class="layout"><div class="rphead">'+_home_yes+'<div class="intro">Tap any book under a pick to open that game there. Best line is highlighted.</div>\n</div>'+'<main class="rp-page" id="home" data-day="'+('game' if _home_pick_tabs else 'off')+'">'+_cnote_home+_yestr+'\n'+_LG_SHARE_HEAD+_panels_html+_combo_wrap+'\n'+_fut_wrap+'\n'+_learn_html+'<div class="home-only rp-hsec" id="rpHomeWin"><div class="rp-hsec-head"><h2>Recent winners</h2></div><div class="rp-hgrid" id="rpHomeWinGrid"></div></div>\n'
    '<div class="home-only rp-hsec rp-hgrid2"><div><div class="rp-hsec-head"><h2>Up next</h2></div><ul class="rp-nextlist" id="rpNextList"><li class="rp-next-empty">Checking the board&hellip;</li></ul></div>'
    '<div><div class="rp-hsec-head"><h2>News</h2></div><div class="card newscar" id="rpNewsCar" aria-label="news carousel"></div><div class="card carallpop" id="rpCarAllPop" hidden></div></div></div>\n'
+'<script>(function(){\nfunction esc(s){var M={"&":"&amp;","<":"&lt;",">":"&gt;",\'"\':"&quot;"};return String(s==null?"":s).replace(/[&<>"]/g,function(c){return M[c];});}\nfunction ptNow(){try{return new Date(new Date().toLocaleString("en-US",{timeZone:"America/Los_Angeles"}));}catch(e){return new Date();}}\nfunction ptDate(){var p={};new Intl.DateTimeFormat("en-CA",{timeZone:"America/Los_Angeles",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date()).forEach(function(x){p[x.type]=x.value;});return p.year+"-"+p.month+"-"+p.day;}\nfunction fmtT(d){try{return d.toLocaleString("en-US",{timeZone:"America/Los_Angeles",weekday:"short",hour:"numeric",minute:"2-digit"}).replace(",","")+" PT";}catch(e){return "";}}\n/* Recent winners: the verified file only, same gate as the Wooder tab - every leg threshold_met\n   AND Kalshi settled YES. Exactly the winners the file carries; no placeholder card, ever. */\nfetch("slates/recent_winners.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){\n var box=document.getElementById("rpHomeWinGrid");if(!box)return;\n var ws=((j&&j.winners)||[]).filter(function(w){if(!w||!Array.isArray(w.legs)||!w.legs.length)return false;var sel=w.selection_only===true&&w.placement==="not_placed"&&w.result==="won"&&w.grade_basis==="verified_selection_stats";if(w.selection_only===true&&!sel)return false;return w.legs.every(function(l){return l.threshold_met===true&&(sel||l.kalshi_result==="yes");});}).slice(0,4);\n if(!ws.length){box.innerHTML=\'<div class="rp-winner2"><p>No verified recent winners right now.</p></div>\';return;}\n box.innerHTML=ws.map(function(w){\n  var ls=w.legs||[];var sp=(String(w.title||"").split(" - ")[0])||"Picks";\n  var nm=String(w.title||"");var i=nm.indexOf(" - ");if(i>0)nm=nm.slice(i+3);\n  return \'<article class="rp-winner2"><div class="rp-winner2-top"><span>\'+esc(sp)+(w.date_label?" · "+esc(w.date_label):"")+\'</span><span class="rp-wbadge">\'+ls.length+\' / \'+ls.length+\' hit</span></div>\'\n   +\'<h3>\'+esc(nm)+\'</h3>\'+(w.selection_only===true?\'<p>Not placed</p>\':\'\')+\'<p>\'+ls.map(function(l){return esc(l.player)+" "+esc(l.market);}).join(" · ")+\'</p></article>\';\n }).join("");\n}).catch(function(){var box=document.getElementById("rpHomeWinGrid");if(box)box.innerHTML=\'<div class="rp-winner2"><p>Recent winners unavailable right now.</p></div>\';});\n/* Futures count: futures.json unsettled entries. */\nfetch("futures.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){\n var n=(Array.isArray(j)?j:((j&&j.futures)||[])).filter(function(f){return f&&typeof f==="object"&&!f.settlement;}).length;\n var a=document.getElementById("rpFutCount");if(a)a.textContent=n?n+" live":"";\n var b=document.getElementById("rpWaitFut");if(b)b.textContent=n?n+" picks live all season":"Season-long picks, tracked live";\n}).catch(function(){});\n/* Wooder Ice wait card: today\'s ticket progress from the same file the Wooder tab reads. */\nfetch("slates/wooder_tickets.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){\n var el=document.getElementById("rpWaitWooder");if(!el)return;\n var ts=((j&&j.tickets)||[]);if(!ts.length)return;\n var t=ts[0],ls=t.legs||[];if(!ls.length)return;\n var won=ls.filter(function(l){return l.status==="won";}).length,lost=ls.filter(function(l){return l.status==="lost";}).length;\n var nxt=ls.filter(function(l){return l.status!=="won"&&l.status!=="lost";})[0];\n el.textContent=(won+lost===0?"Tracking live":won+" of "+ls.length+" won");\n /* Sync with the authoritative Wooder tab tracker: when its live-ESPN pill shows real progress,\n    mirror that exact text here; while it shows the unavailable fallback, keep "Tracking live". */\n var syncW=function(){var p=document.querySelector("#st-wooder .wi-progress");var tx=p?p.textContent.trim():"";if(/^\d+ of \d+ won/.test(tx)){el.textContent=tx;return true;}return false;};\n var syncN=0;var syncIv=setInterval(function(){if(syncW()||++syncN>15)clearInterval(syncIv);},1500);\n}).catch(function(){});\n/* Up next: same ESPN scoreboard lanes the sidebar uses; next 6 across sports, PT times. */\nvar LG=[["NFL","football/nfl"],["CFB","football/college-football"],["NBA","basketball/nba"],["NCAAB","basketball/mens-college-basketball"],["NHL","hockey/nhl"],["MLB","baseball/mlb"],["WNBA","basketball/wnba"],["NWSL","soccer/usa.nwsl"],["MLS","soccer/usa.1"]];\nvar out=[],done=0;\nLG.forEach(function(g){\n fetch("https://site.api.espn.com/apis/site/v2/sports/"+g[1]+"/scoreboard?cb="+Date.now(),{cache:"no-store"}).then(function(r){return r.ok?r.json():null;}).then(function(sb){\n  ((sb&&sb.events)||[]).forEach(function(ev){\n   var c=(ev.competitions||[])[0]||{},st=(c.status&&c.status.type)||{};\n   if(st.state!=="pre")return;\n   var d=new Date(ev.date||c.date);if(isNaN(d.getTime()))return;\n   var aw="",hm="";(c.competitors||[]).forEach(function(x){var ab=(x.team||{}).abbreviation||"";if(x.homeAway==="home")hm=ab;else aw=ab;});\n   if(!aw||!hm)return;\n   out.push({lg:g[0],mt:aw+" @ "+hm,d:d});\n  });\n }).catch(function(){}).then(function(){\n  if(++done<LG.length)return;\n  out.sort(function(a,b){return a.d-b.d;});\n  var now=ptNow();out=out.filter(function(x){return x.d>=now;}).slice(0,6);\n  var ul=document.getElementById("rpNextList");\n  if(ul)ul.innerHTML=out.length?out.map(function(x){return \'<li><span class="lg">\'+esc(x.lg)+\'</span><span class="mt">\'+esc(x.mt)+\'</span><span class="tm">\'+esc(fmtT(x.d))+\'</span></li>\';}).join(""):\'<li class="rp-next-empty">Nothing on the board yet.</li>\';\n  var on=document.getElementById("rpOffNext");if(on&&out.length)on.textContent=out[0].lg+" · "+out[0].mt+" · "+fmtT(out[0].d);\n  else if(on)on.textContent="Nothing on the board yet";\n });\n});\n})();</script>'+'<div class="ultrix-sync-line home-only">*live sync connection between feeds powered by UltRix algorithm</div>\n'+_tail_html+'</main>'
    '<aside><div class="col-head"><div class="sect">Upcoming Events</div><span class="sub" id="rpAsideSub"></span></div><div class="card" id="rpGames"></div><div id="rpPredWrap" class="home-only" style="display:none"><div class="col-head" style="margin-top:18px"><div class="sect">Predictions by UltRix</div></div><div class="card" id="rpPred"></div></div></aside></div>\n')
    _V2_ASSETS='<style>'+INDEX_V2_CSS+'</style>'

    # Predictions by UltRix (todo-01M3QBSB8S3YA86RQTDC5MKDK8, Dardan 12:55 via main: UltRix core-level
    # across the site): hydrates the aside panel from the analysis lane's ultrix_record.json dual-emit
    # (same record shape as wooder_record.json). Coexists with renderPred (index_v2.js, predictions.json):
    # linked/resolved rows render in a dedicated rpPredLinked div prepended inside #rpPred; this code
    # NEVER hides the wrap - renderPred owns visibility for the forecasts, we only unhide when linked
    # rows exist. Empty/absent ultrix feed = our div removed, forecasts untouched (regression guard
    # for the 60s refetch). 60s refetch, cache-busted; failures only drop our own block.
    _SHELL+=('\n<script>(function(){'
    r'var wrap=document.getElementById("rpPredWrap");var box=document.getElementById("rpPred");if(!wrap||!box)return;'
    r'var MNY=/\$\s?\d|fancash|\bto pay\b|\bpayout\b|\bstake\b|\bwager\b/i;function pubm(s){s=String(s==null?"":s);if(!MNY.test(s))return s;return s.split(" - ").filter(function(p){return !MNY.test(p);}).join(" - ").trim();}'
    r'function esc(s){var M={"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"};return pubm(s).replace(/[&<>"]/g,function(c){return M[c];});}'
    r'function pill(p){var st=String(p.status||p.result||"").toLowerCase();var m={won:["#0b6e5f","W"],lost:["#e5484d","L"],push:["#8a8f98","P"]};var x=m[st];if(x)return "<span style=\"color:"+x[0]+";font-size:11px;font-weight:700\">"+x[1]+"</span>";return "<span style=\"color:#b07708;font-size:11px;font-weight:700\">"+esc(st||"open")+"</span>";}'
    r'var MM={anytime_td:"Anytime TD",home_run:"Home Run",ml:"ML",passing_yards:"Passing Yds",pass_td:"Pass TD",receptions:"Receptions",rushing_yards:"Rush Yds",total_over:"Total Over",first_td:"First TD"};'
    r'function row(p){var who=esc(p.player||p.team||"");var mk=esc(MM[p.market]||p.market||"");var mu=p.matchup?(" &middot; "+esc(p.matchup)):"";var vn=p.venue?esc(p.venue):"";var pr=(p.price!=null?esc(String(p.price)):"");'
    r'return "<div style=\"display:flex;justify-content:space-between;align-items:baseline;font-size:13px;margin-top:4px\"><span><b>"+who+"</b> <span style=\"color:#8a8f98\">"+mk+mu+"</span></span><span style=\"white-space:nowrap\">"+(vn?("<span style=\"color:#8a8f98;font-size:11px\">"+vn+(pr?" "+pr:"")+"</span> "):"")+pill(p)+"</span></div>";}'
    r'function paint(j){var u=(j&&j.ultrix)||{};var lp=u.linked_predictions||[];var rs=u.resolved||[];'
    r'var old=document.getElementById("rpPredLinked");if(old)old.parentNode.removeChild(old);'
    r'if(!lp.length&&!rs.length){return;}'
    r'var h="";'
    r'if(lp.length){h+="<div style=\"font-size:12px;color:#8a8f98;margin:2px 0 4px\">Live from UltRix-linked sources</div>"+lp.map(row).join("");}'
    r'if(rs.length){h+="<div style=\"margin-top:10px;border-top:1px solid #e4e2de;padding-top:8px\"><div style=\"font-size:11px;font-weight:700;letter-spacing:.09em;text-transform:uppercase;color:#8a8f98\">Resolved</div>"+rs.slice(0,5).map(row).join("")+"</div>";}'
    r'if(u.linked_asks!=null||u.resolution_verified!=null){h+="<div style=\"font-size:11px;color:#8a8f98;margin-top:6px\">"+(u.linked_asks||0)+" linked &middot; "+(u.resolution_verified||0)+" verified</div>";}'
    r'var d=document.createElement("div");d.id="rpPredLinked";d.innerHTML=h;'
    r'if(box.firstChild)box.insertBefore(d,box.firstChild);else box.appendChild(d);'
    r'wrap.style.display="";}'
    r'function load(){fetch("slates/ultrix_record.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(j){paint(j||{});}).catch(function(){var old=document.getElementById("rpPredLinked");if(old)old.parentNode.removeChild(old);});}'
    r'load();setInterval(load,60000);'
    r'})();</script>')
    _kal_watch=[]
    if os.environ.get('RP_KAL_TICKER')=='1':
        for _p in man.get('picks',[]):
            _k=_p.get('kalshi') or {}
            _u=(_k.get('url') or '').rstrip('/')
            _g=_p.get('game') or {}
            _lg=_p.get('espn_league') or ''
            if not (_u and _g.get('eid') and _lg and isinstance(_k.get('cents'),(int,float))): continue
            if (_kal_explicit(_k) or ('',''))[1]=='no': continue  # the watch line reads a team market's YES ask: a NO-side entry is not that price
            _awa=(_meta_for(_lg,_g.get('away','')).get('abbr') or '').upper()
            _hom=(_meta_for(_lg,_g.get('home','')).get('abbr') or '').upper()
            _kt=_k.get('team','') or ''
            _sfx=(_meta_for(_lg,_kt).get('abbr') or _meta_for(_lg,_kt.rstrip('.')).get('abbr') or '').upper()
            if not _sfx:
                _ktn=_kt.rstrip('.').lower()
                if _ktn and _ktn in (_g.get('away','') or '').lower(): _sfx=_awa
                elif _ktn and _ktn in (_g.get('home','') or '').lower(): _sfx=_hom
            if not (_awa and _hom and _sfx): continue
            _kal_watch.append({'eid':_g['eid'],'lg':_lg,'ev':_u.split('/')[-1].upper(),'entry':_k['cents'],'sfx':_sfx,'awa':_awa,'hom':_hom})
    _V2_SCRIPTS='<script>window.RP_TABS='+json.dumps(RP_TABS,separators=(',',':'))+';window.RP_KAL_TICKER='+(str(len(_kal_watch)) if os.environ.get('RP_KAL_TICKER')=='1' else '0')+';window.RP_KAL_WATCH='+json.dumps(_kal_watch,separators=(',',':'))+';</script><script>'+INDEX_V2_JS+'</script>'
else:
    _SHELL=('<h1><a href="index.html"><span class="tick">&rsquo;</span>RixPicks</a></h1>\n'
    f'<div class="status">{html.escape(man["date_label"])}</div>\n'
    '<div class="intro">Tap any book under a pick to open that game there. Best line is highlighted.</div>\n'
    +_cnote_html+_yestr+'\n'
    '<div class="sect">Today&rsquo;s picks</div>\n'
    +chr(10).join(rows)+'\n'
    +parlay_html+'\n'+fut_watch_html+'\n'+nfl_entry+'\n'+_tail_html)
    _V2_ASSETS=''
    _V2_SCRIPTS=''
page=f'''<!DOCTYPE html>
<!-- 'RixPicks design system v{RP_DESIGN} - LOCKED (user, Sep 24 2026). Daily builds change picks content only. -->
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>&rsquo;RixPicks</title>
<link rel="icon" href="favicon.ico?v={{build_sha}}" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="favicon-32.png?v={{build_sha}}">
<link rel="apple-touch-icon" href="apple-touch-icon.png?v={{build_sha}}">
<link rel="manifest" href="site.webmanifest?v={{build_sha}}">
<script src="https://cdn.onesignal.com/sdks/web/v16/OneSignalSDK.page.js" defer></script>
<script>window.OneSignalDeferred=window.OneSignalDeferred||[];OneSignalDeferred.push(async function(OneSignal){{try{{await OneSignal.init({{appId:"5e86ebe3-a135-4984-9623-db83a0f1840c",serviceWorkerPath:"OneSignalSDKWorker.js",serviceWorkerParam:{{scope:(location.pathname.indexOf("/rixpicks/")===0?"/rixpicks/":"/")}}  /* Sep 26: SW scope must match the ORIGIN's path root - rix-picks.com serves at /, github.io at /rixpicks/; a hardcoded /rixpicks/ scope makes subscriptions impossible on the custom domain */}});try{{OneSignal.Notifications.addEventListener("permissionChange",function(granted){{if(granted&&!localStorage.getItem("rp_gc_push")){{rpGcEvent("new-user-push","rp_gc_push");}}}});}}catch(e){{}}}}catch(e){{}}}});</script>
<script>{ARB_INJECT}</script>
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta name="apple-mobile-web-app-title" content="RixPicks">
<meta name="theme-color" content="#000000">
<meta property="og:type" content="website">
<meta property="og:url" content="https://rix-picks.com/">
<meta property="og:title" content="&rsquo;RixPicks">
<meta property="og:description" content="Free picks, live tracked, every league in one place. Built in public - the record is never edited.">
<meta property="og:image" content="https://rix-picks.com/og-card.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="&rsquo;RixPicks">
<meta name="twitter:description" content="Free picks, live tracked, every league in one place. Built in public - the record is never edited.">
<meta name="twitter:image" content="https://rix-picks.com/og-card.png">
<meta name="description" content="&rsquo;RixPicks picks of the day. Tap any book under a pick to open that game there.">
<style>
*{{margin:0;box-sizing:border-box}}
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;background:#f7f6f4;color:#1b1b1f;min-height:100vh;overscroll-behavior-y:contain}}
.wrap{{max-width:680px;margin:0 auto;padding:28px 18px 60px}}
h1{{font-size:26px;font-weight:800;letter-spacing:-0.01em}}
h1 .tick{{color:#3BEBF5}}
.status{{color:#6b6b72;font-size:14px;margin-top:6px}}
.intro{{color:#6b6b72;font-size:14px;margin-top:2px}}
.yesrec+.sect{{margin-top:6px}}.sect+.lghead{{margin-top:6px}}
.lghead span{{font-family:'Apple Color Emoji','Segoe UI Emoji','Noto Color Emoji',sans-serif}}.sect{{margin:16px 0 4px;font-size:13px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#6b6b72}}
.pick{{padding:18px 0;border-top:1px solid #e4e2de}}
.pick:first-of-type{{border-top:none}}
.pick-head{{display:flex;align-items:center;gap:10px}}.gamelink{{flex:1;min-width:0}}.meta-grp{{display:inline-flex;align-items:center;gap:8px;flex:none}}.rpmetalink{{display:inline-flex;flex-direction:column;align-items:flex-end;gap:2px;text-decoration:none;color:inherit}}.uo{{display:inline-flex;align-items:center;gap:8px}}.oddslock{{font-size:10px;letter-spacing:.4px;color:#8a8f98;text-transform:uppercase;white-space:nowrap}}@media (max-width:600px){{.oddslock .lkbr{{display:block;height:0;overflow:hidden}}.oddslock{{text-align:right}}}}.rpchatlink{{display:inline-flex;align-items:center;gap:3px;text-decoration:none;color:#8a8f98;font-size:11px;line-height:1;margin-left:-2px}}
.gamelink{{display:flex;align-items:center;gap:10px;flex:1;color:inherit;text-decoration:none;min-width:0}}
.chev{{color:#55555c;text-decoration:none}}
.mrow{{display:flex;align-items:center;gap:10px;padding:10px 0;border-top:1px solid #e4e2de;font-size:14px}}
.mrow:first-of-type{{border-top:none}}
.mrow .bk{{font-weight:700;width:52px;flex:none}}
.mrow .side{{flex:1;min-width:0}}
.mrow .pr{{font-weight:600;color:#2f8f7d;white-space:nowrap}}
.mrow a{{color:inherit;text-decoration:none}}
.back{{color:#6b6b72;font-size:14px;text-decoration:none}}
.score{{font-size:14px;color:#6b6b72;margin-top:4px}}
@media (prefers-color-scheme: dark){{.chev{{color:#55555c}}.mrow{{border-top-color:#2a2a2e}}.mrow .pr{{color:#3aa895}}.back,.score{{color:#9a9aa3}}}}
.num{{color:#6b6b72}}
.name{{font-weight:600;font-size:17px;flex:1}}
.odds{{color:#2f8f7d;font-weight:600;white-space:nowrap;line-height:1}}
.sub{{color:#6b6b72;font-size:14px;margin:6px 0 12px}}
.chips{{display:flex;flex-wrap:wrap;gap:8px}}
.chip{{display:inline-flex;align-items:center;gap:6px;min-height:36px;padding:6px 12px;border-radius:999px;border:none;color:#1b1b1f;text-decoration:none;font-size:13px;font-weight:600;background:#fff}}
.chip.rpunpriced{{opacity:.45}}  /* watchdog Sep 26: explicit unpriced state - dimmed, em-dash, inert */
.bklogo{{width:16px;height:16px;border-radius:3px;flex:none}}
.chip.best{{font-weight:800}}
.rec{{font-weight:600;font-size:16px;padding:8px 0 1px}}
.units{{color:#8a8f98;font-size:13px;font-weight:600;line-height:1}}
.rpstart{{color:#8a8f98;font-size:12px;font-weight:600;line-height:1;margin:2px 0 0}}
.unitmath{{color:#8a8f98;font-size:13px;margin-top:8px}}
.legs{{padding-left:20px;font-size:15px;line-height:1.7}}
.note{{color:#6b6b72;font-size:13px;margin-top:6px}}
.yesrec{{color:#6b6b72;font-size:13px;margin-top:2px}}

.lghead{{color:#6b6b72;font-size:12px;font-weight:700;letter-spacing:.09em;text-transform:uppercase;margin:16px 0 4px;display:flex;align-items:center}}
.lghead:first-of-type{{margin-top:6px}}
.cpx{{margin:8px 0 2px;font-size:13px;color:#9a9aa3}}
.cpx span{{margin-right:12px;font-weight:600}}
.foot{{margin-top:34px;color:#8a8a91;font-size:12px;line-height:1.6}}
#rpModal{{display:none;position:fixed;inset:0;background:rgba(20,20,25,.55);align-items:center;justify-content:center;z-index:50}}
#rpModal .box{{background:#fff;border-radius:14px;padding:22px 20px;max-width:340px;width:88%}}
#rpModal h3{{font-size:16px;margin-bottom:6px}}
#rpModal p{{font-size:13px;color:#6b6b72;margin-bottom:12px}}
#rpState{{width:100%;padding:10px;border:1px solid #e4e2de;border-radius:8px;font-size:15px;margin-bottom:12px}}
#rpShareLoc{{width:100%;padding:11px;border:none;border-radius:8px;background:#2f8f7d;color:#fff;font-size:15px;font-weight:600;cursor:pointer}}
#rpLocSkip{{width:100%;margin-top:8px;padding:10px;border:1px solid #d8d6d2;border-radius:8px;background:none;color:#6b6b72;font-size:14px;cursor:pointer}}
.rpstate-link{{color:#2f8f7d;cursor:pointer;text-decoration:underline}}
#rpA2hs{{display:none;position:fixed;inset:0;background:rgba(20,20,25,.55);align-items:center;justify-content:center;z-index:60}}
#rpA2hs .box{{background:#fff;border-radius:14px;padding:22px 20px;max-width:340px;width:88%;text-align:center}}
#rpA2hs h3{{font-size:16px;margin-bottom:4px}}
#rpA2hs .plat{{font-size:11px;letter-spacing:1px;text-transform:uppercase;color:#2f8f7d;font-weight:700;margin-bottom:12px}}
#rpA2hs ol{{text-align:left;font-size:13px;color:#3a3a40;margin:0 0 16px 0;padding-left:20px}}
#rpA2hs ol li{{margin-bottom:8px}}
#rpA2hs .nav{{display:flex;gap:8px}}
#rpA2hs .nav button{{flex:1;padding:11px;border:none;border-radius:8px;font-size:14px;font-weight:600;cursor:pointer}}
#rpA2hs .primary{{background:#2f8f7d;color:#fff}}
#rpA2hs .ghost{{background:#eee;color:#555}}
#rpA2hs .dots{{font-size:10px;color:#bbb;margin-top:12px;letter-spacing:3px}}
.ls{{display:none;align-items:center;gap:5px;font-size:11px;font-weight:700;color:#2f8f7d;white-space:nowrap;margin:5px 0 2px}}
.ls.on{{display:flex}}
.ls .dot{{width:6px;height:6px;border-radius:50%;background:#e5484d;animation:rpblink 1.2s infinite}}
.ls.won{{color:#3ecf6f}}
.ls.lost{{color:#e5484d}}
.ls.push{{color:#8a8f98}}
@keyframes rpblink{{0%,100%{{opacity:1}}50%{{opacity:.25}}}}
#rpPull{{position:fixed;top:0;left:0;right:0;height:56px;display:flex;align-items:center;justify-content:center;background:#f7f6f4;color:#2f8f7d;font-size:13px;font-weight:600;transform:translateY(-100%);z-index:60;pointer-events:none}}
.spin{{width:14px;height:14px;border:2px solid #cde3dd;border-top-color:#2f8f7d;border-radius:50%;animation:rpSpin .8s linear infinite;margin-right:8px;display:inline-block}}
@keyframes rpSpin{{to{{transform:rotate(360deg)}}}}
@media (prefers-color-scheme: dark){{
body{{background:#000;color:#ececf1}}
h1 .tick{{color:#3BEBF5}}
.odds,.rpstate-link{{color:#3aa895}}
.status,.intro,.sect,.num,.sub,.note{{color:#9a9aa3}}
.pick{{border-top-color:#2a2a2e}}
.chip{{background:#0a0a0c;border:1px solid #232328;color:#ececf1}}
.foot{{color:#6f6f78}}
#rpModal{{background:rgba(0,0,0,.6)}}
#rpModal .box{{background:#000;border:1px solid #2a2a2e}}
#rpModal h3{{color:#ececf1}}
#rpModal p{{color:#9a9aa3}}
#rpLocSkip{{border-color:#2a2a2e;color:#9a9aa3}}
#rpA2hs{{background:rgba(0,0,0,.6)}}
#rpA2hs .box{{background:#000;border:1px solid #2a2a2e}}
#rpA2hs h3{{color:#ececf1}}
#rpA2hs ol{{color:#c8c8d0}}
#rpA2hs .ghost{{background:#111114;color:#9a9aa3}}
#rpA2hs .dots{{color:#555}}
.ls{{color:#3ec9a0}}
#rpState{{background:#000;color:#ececf1;border-color:#2a2a2e}}
#rpGeoNote{{color:#3aa895 !important}}
#rpPull{{background:#000;color:#3aa895}}
.spin{{border-color:#2a4a44;border-top-color:#3aa895}}
.chip[data-bk="FD"]{{background:#12283d !important;border-color:#12283d !important;color:#5aa9e8 !important}}
.chip[data-bk="TSB"]{{background:#0d1b2e !important;border-color:#0d1b2e !important;color:#4d94ff !important}}
.chip[data-bk="HR"]{{background:#2e2614 !important;border-color:#2e2614 !important;color:#d8b84e !important}}
.chip[data-bk="MGM"]{{background:#2b2517 !important;border-color:#2b2517 !important;color:#cdb271 !important}}
.chip[data-bk="BR"]{{background:#10262f !important;border-color:#10262f !important;color:#4fc3e8 !important}}
.chip[data-bk="KAL"]{{background:#0f2a22 !important;border-color:#0f2a22 !important;color:#3ed0a8 !important}}
.chip[data-bk="POLY"]{{background:#122536 !important;border-color:#122536 !important;color:#5aa9e0 !important}}
.chip[data-bk="B365"]{{background:#2a2410 !important;border-color:#2a2410 !important;color:#e0cd6a !important}}
.chip[data-bk="FAN"]{{background:#232326 !important;border-color:#232326 !important;color:#d8d8dc !important}}
}}
</style>{_V2_ASSETS}<meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate"></head><body>
<div id="rpPull"></div>
<div class="wrap">
{_SHELL}
<div id="rpModal" role="dialog" aria-modal="true" aria-label="Location sharing"><div class="box">
<h3>One quick thing</h3>
<p>Share your location once so taps open the right product &mdash; sportsbook where it&rsquo;s live, prediction markets everywhere else. Location is required for market links. Saved on this device.</p>
<div id="rpGeoNote" style="font-size:12px;color:#2f8f7d;margin-bottom:10px"></div>
<button id="rpShareLoc" onclick="rpShareLoc()">Share my location</button>
<button id="rpLocSkip" onclick="rpLocDismiss()">Not now</button>
</div></div>
<div id="rpA2hs"><div class="box">
<div class="plat" id="rpA2hsPlat"></div>
<h3>Add RixPicks to your Home Screen</h3>
<ol id="rpA2hsSteps"></ol>
<div class="nav"><button class="ghost" id="rpA2hsBack" onclick="rpA2hsStep(-1)">Back</button><button class="primary" id="rpA2hsNext" onclick="rpA2hsStep(1)">Next</button></div>
<div class="dots" id="rpA2hsDots"></div>
</div></div>
<script>
const RP_FD={json.dumps(RP_FD)};const RP_DK={json.dumps(RP_DK)};
let RP_MARKETS={json.dumps(_MARKETS,separators=(',',':'))};  /* canonical market truth records (Matrix-mining design 9/26) - chips carry data-mr indexes; never parse text into numbers */
const RP_L={{FD:RP_FD,DK:RP_DK,MGM:{json.dumps(RP_MGM)},B365:{json.dumps(RP_B365)},FAN:{json.dumps(RP_FAN)},TSB:{json.dumps(RP_TSB)},HR:{json.dumps(RP_HR)},BR:{json.dumps(RP_BR)}}};
const RP_COMBO_NONTAP={'true' if (man.get('parlay') and combo_nontap) else 'false'};
const RP_MOB=/iPhone|iPad|iPod|Android/i.test(navigator.userAgent);
if(location.protocol==='http:'&&/(^|\.)rix-picks\.com$/.test(location.hostname)){{location.replace('https://'+location.host+location.pathname+location.search+location.hash);}}
const RP_STANDALONE=(navigator.standalone===true)||window.matchMedia('(display-mode: standalone)').matches;
function rpOpen(u){{if(RP_STANDALONE){{location.assign(u);}}else{{window.open(u,'_blank','noopener');}}}}
if(RP_STANDALONE){{document.addEventListener('click',function(e){{const a=e.target.closest('a[target="_blank"]');if(a&&!a.onclick&&a.href){{e.preventDefault();location.assign(a.href);}}}},true);}}
/* U-GEO-002 (user Sep 26 12:27 PM): ONE arm-level legality table as DATA at core - arms, never parent brands (DK Sportsbook != DK Predictions; the dead pre-rebrand arm never renders). Unresolved state fails closed to the prediction-market set (federally-regulated class), state prompt stays. */
const RP_LEGAL_STATE={json.dumps(TABLE,sort_keys=True)};const RP_LEGAL_ASOF='{RP_LEGAL_ASOF}';const RP_LEGAL_BI={{"OH": ["KAL"], "TN": ["KAL"]}};
const RP_PM_DEFAULT=['KAL','POLY','DKP','FDP'];
function rpBookLive(b,st){{if(!st)return RP_PM_DEFAULT.indexOf(b)!==-1;const L=RP_LEGAL_STATE[st];return L?L.indexOf(b)!==-1:false;}}
function rpPm(el){{if(el.dataset.pm&&el.dataset.nopm!=='1')return el.dataset.pm;const mr=el.closest?el.closest('.mrow'):null;if(mr&&mr.dataset.pm&&mr.dataset.nopm!=='1')return mr.dataset.pm;return null;}}
/* C-4.5: a chip's venue address is in its href only once a state has resolved; with none the href is '#' and the address
   waits in data-href (the build's own link) and data-dest (where a tap would go). rpGo sets the real href when it opens. */
function rpHrefOf(a){{const h=a.getAttribute('data-href')||a.getAttribute('href');return (h&&h!=='#')?h:null;}}
function rpDest(a,st){{const b=a.dataset.book;
 if(a.dataset.platform==='1'&&!a.getAttribute('data-sb'))return null;  /* inspector Sep 26 interim: platform-arm root URLs are NOT tap destinations - non-tappable until event-level deep links land */
 if(rpBookLive(b,st)){{const sb=a.getAttribute('data-sb')||a.getAttribute('data-sbt');if(sb)return sb.replaceAll('{{state}}',st.toLowerCase());return rpHrefOf(a);}}
 return rpPm(a);}}
function rpGo(a,st){{const b=a.dataset.book;
 if(b==='POLY'&&RP_MOB&&a.dataset.app){{location.href=a.dataset.app;return;}}
 if(!rpBookLive(b,st)&&b==='FD'&&RP_MOB&&a.dataset.pmapp&&a.dataset.nopm!=='1'){{location.href=a.dataset.pmapp;return;}}
 const d=rpDest(a,st);if(d){{if(st&&a.tagName==='A')a.setAttribute('href',d);rpOpen(d);}}return;}}

function rpTerm(st){{const sb=RP_FD.includes(st)||RP_DK.includes(st);const ntap=(typeof RP_COMBO_NONTAP!=='undefined'&&RP_COMBO_NONTAP===true);
 const T=(sb?'Parlay':'Combo')+((!sb||ntap)?'<span style="letter-spacing:0">&thinsp;*</span>':'');
 const h=document.getElementById('rpParlayTitle');if(h)h.innerHTML=T;
 const rg=document.getElementById('rpComboReg');if(rg){{rg.style.display=(!sb||ntap)?'':'none';
  if(ntap){{let _ip=false;document.querySelectorAll('.cxleg').forEach(function(l){{if(rpInPlay(l))_ip=true;}});
   rg.textContent=_ip?'* Combo prices are frozen pre-game references - books pull combos in play. Chips go tappable as verified deep links land.':'* Combo prices are live per-book references - build the combo manually at your book. Chips go tappable as verified deep links land.';}}}}
 const nt=document.getElementById('rpParlayNote');if(nt)nt.style.display=nt.textContent?'':'none';}}
function rpInPlay(pk){{try{{const c=pk.dataset.commence;if(c&&Date.now()>=Date.parse(c))return true;}}catch(e){{}}return false;}}
function rpBestStar(pk){{
 // Sep 26: the best-line star follows VISIBLE prices - geo filtering or a price tick can strand
 // it on a hidden/worse chip. Recomputed over visible chips only, max American odds wins.
 try{{
 const chips=[...pk.querySelectorAll('[data-book]')].filter(function(a){{return !a.querySelector('[data-book]');}});let best=null,bestV=-1e18;
 const ph0=rpPickPhase(pk);
 /* star persists in play on the best FROZEN price (inspector Sep 26) - never-blank doctrine */
 chips.forEach(function(a){{
  if(a.offsetParent===null)return;
  if(a.dataset.pmroute==='1')return;  /* F3: generic PM fallbacks are never best-line */
  if(a.dataset.marker==='1')return;  /* interim markers are references, never best-line */
  if(!rpSamePh(a,ph0))return;  /* never compare across phases */
  const v=rpChipML(a);if(v===null)return;
  if(v>bestV){{bestV=v;best=a;}}
 }});
 chips.forEach(function(a){{a.classList.remove('best');a.innerHTML=a.innerHTML.replace(/^\u2605 /,'');}});
 if(best){{best.classList.add('best');best.innerHTML='\u2605 '+best.innerHTML;}}
 }}catch(e){{}}
}}
function rpAllBest(){{document.querySelectorAll('.pick').forEach(rpBestStar);}}
function rpTapify(el,st){{const d=rpDest(el,st);const pmr=!!(d&&!rpBookLive(el.dataset.book,st));let out;
 if(d){{let a=el;if(el.tagName!=='A'){{a=document.createElement('a');for(const at of el.attributes)a.setAttribute(at.name,at.value);a.innerHTML=el.innerHTML;el.replaceWith(a);}}
  const _h0=a.getAttribute('href');if(_h0&&_h0!=='#'&&!a.hasAttribute('data-href'))a.setAttribute('data-href',_h0);
  if(st){{a.setAttribute('href',d);a.removeAttribute('data-dest');}}else{{a.setAttribute('href','#');a.setAttribute('data-dest',d);}}
  a.setAttribute('onclick','return rpRoute(event,this)');a.setAttribute('target','_blank');a.setAttribute('rel','noreferrer');a.classList.remove('rpnontap');a.classList.remove('rppending');out=a;}}
 else{{let sp=el;if(el.tagName!=='SPAN'){{sp=document.createElement('span');for(const at of el.attributes)sp.setAttribute(at.name,at.value);sp.innerHTML=el.innerHTML;el.replaceWith(sp);}}
  sp.removeAttribute('href');sp.removeAttribute('onclick');sp.removeAttribute('target');sp.removeAttribute('rel');sp.classList.add('rpnontap');out=sp;}}
 /* F3: a prediction-market fallback route never wears sportsbook numbers; restore them when the book is live */
 if(pmr){{if(!out.dataset.pmrprice){{const m=out.innerHTML.match(/^\s*([+-]\d+)\s*$/)||out.innerHTML.match(/ ([+-]\d+)$/);if(m)out.dataset.pmrprice=m[1];}}
  out.innerHTML=out.innerHTML.replace(/^\s*[+-]\d+\s*$/,'').replace(/ [+-]\d+$/,'');out.dataset.pmroute='1';}}
 else{{if(out.dataset.pmrprice&&out.innerHTML.indexOf(out.dataset.pmrprice)<0){{out.innerHTML=(out.innerHTML?out.innerHTML+' ':'')+out.dataset.pmrprice;}}
  delete out.dataset.pmrprice;delete out.dataset.pmroute;}}}}
function rpRowAvail(el,st){{return rpBookLive(el.dataset.book,st)||!!rpPm(el);}}
function rpStrip(el){{el.removeAttribute('href');el.removeAttribute('onclick');el.removeAttribute('target');el.removeAttribute('rel');el.classList.add('rpnontap');}}
function rpGate(el){{if(!(el.getAttribute('href')||el.getAttribute('data-sb')||el.getAttribute('data-sbt')||el.getAttribute('data-pm'))){{rpStrip(el);el.style.display='';return;}}  /* no-route price reference: visibly inert, never prompts */
 const h=el.getAttribute('href');if(h&&!el.getAttribute('data-sb'))el.setAttribute('data-sb',h);rpStrip(el);el.style.display='';el.classList.remove('rpnontap');el.setAttribute('onclick','return rpRoute(event,this)');}}  /* unresolved state: visible, route-stripped, tap opens the state prompt */
function rpFilter(st){{window.rpSt=st;rpTerm(st);
 /* U-GEO-001 amendment (user Sep 26 12:27 PM): visibility is state-scoped - a book with no legal route in the resolved state does NOT render (no inert prices, no markers). The resolved SET is identical on every surface; ranges/star compute over exactly it. Unresolved state = fail-closed nationwide set (KAL/POLY). */
 document.querySelectorAll('[data-book]').forEach(function(el){{
  if(el.querySelector('[data-book]')){{  /* container rows (LIVE MARKETS): children decide, row follows */
   let _any=false;
   el.querySelectorAll('[data-book]').forEach(function(a){{
    if(a.querySelector('[data-book]'))return;
    if(rpBookLive(a.dataset.book,st)){{a.style.display='';delete a.dataset.marker;rpTapify(a,st);_any=true;}}
    else{{a.style.display='none';delete a.dataset.marker;}}
   }});
   el.style.display=_any?'':'none';
   return;}}
  if(!rpBookLive(el.dataset.book,st)){{el.style.display='none';delete el.dataset.marker;return;}}
  el.style.display='';delete el.dataset.marker;rpTapify(el,st);
 }});
 if(window.rpCxStar)rpCxStar();rpAllBest();rpAllLineShops(); }}
const RP_CODES=[{','.join('"%s"'%c for c,_ in RP_STATES)}];
function rpRoute(e,a){{e.preventDefault();const st=rpFreshState();  /* one guarded reader: a tap never dies on a storage error (cleared or blocked site data) - it asks for location again */
 if(!st){{window.__rpChip=a;rpAsk(false);return false;}}  /* his rule Sep 26 + tester freshness gate: taps need a CURRENT shared+verified location - expired fixes go back through the prompt */
 rpGo(a,st);return false;}}
function rpShareLoc(){{  /* the ONLY way state resolves now (his verbatim Sep 26 1:52 PM): no manual pick, no preview */
 if(!navigator.geolocation){{rpNote('This browser has no location services. Markets need your location - try another browser.');return;}}
 rpNote('Checking your location…');
 navigator.geolocation.getCurrentPosition(function(pos){{
  fetch('https://api.bigdatacloud.net/data/reverse-geocode-client?latitude='+pos.coords.latitude.toFixed(2)+'&longitude='+pos.coords.longitude.toFixed(2)+'&localityLanguage=en').then(r=>r.json()).then(j=>{{
   const code=(j.principalSubdivisionCode||'').split('-')[1]||'';
   if(code&&RP_CODES.indexOf(code)>=0){{
    rpLSSet('rp_state',code);rpLSSet('rp_state_src','gps');rpLSSet('rp_state_gps',code);rpLSSet('rp_state_ts',String(Date.now()));
    document.getElementById('rpModal').style.display='none';rpLabel();
    if(window.__rpChip){{const c=window.__rpChip;window.__rpChip=null;rpGo(c,code);}}else{{rpMaybeA2HS();}}
   }}else{{rpNote('Could not resolve your state from that location - tap to retry.');}}
  }}).catch(()=>rpNote('Location lookup failed - tap to retry.'));
 }},function(err){{rpNote((err&&err.code===1)?'Location is off for this site in your browser. Turn it on for rix-picks.com, then tap Share my location.':'Could not get your location - tap Share my location to retry.');}},{{timeout:9000}});}}
function rpLabel(){{try{{const el=document.getElementById('rpStateLabel');const st=rpLSGet('rp_state');if(st){{rpFilter(st);rpAllBest();rpAllLineShops();}}if(el){{el.textContent=st?('Your state: '+st+' (verified)'):'Share/update location';}}}}catch(e){{}}}}
function rpNote(t){{const n=document.getElementById('rpGeoNote');if(n)n.textContent=t||'';}}
function rpAsk(manualOnly){{window.__rpChip=window.__rpChip||null;
 rpNote('');document.getElementById('rpModal').style.display='flex';
 rpShareLoc();}}
function rpEdit(){{window.__rpChip=null;rpAsk(false);}}  /* change state = re-verify via location; there is no manual path (his rule Sep 26) */
const RP_A2HS=[{{plat:'iPhone &middot; Safari',steps:['Tap the <b>Share</b> button (square with an up arrow) in Safari&rsquo;s toolbar.','Scroll down and tap <b>Add to Home Screen</b>.','Tap <b>Add</b> - RixPicks now opens full-screen, like an app.']}},{{plat:'Android &middot; Chrome',steps:['Tap the <b>&#8942;</b> menu (top right) in Chrome.','Tap <b>Add to Home screen</b>.','Tap <b>Install</b> - RixPicks now opens full-screen, like an app.']}}];
let rpA2hsI=/iPhone|iPad|iPod/i.test(navigator.userAgent)?0:1;
function rpA2hsRender(){{const c=RP_A2HS[rpA2hsI];document.getElementById('rpA2hsPlat').innerHTML=c.plat;
 document.getElementById('rpA2hsSteps').innerHTML=c.steps.map(x=>'<li>'+x+'</li>').join('');
 document.getElementById('rpA2hsBack').style.visibility=rpA2hsI===0?'hidden':'visible';
 document.getElementById('rpA2hsNext').textContent=rpA2hsI===RP_A2HS.length-1?'Done':'Next';
 document.getElementById('rpA2hsDots').innerHTML=RP_A2HS.map((_,i)=>i===rpA2hsI?'&#9679;':'&#9675;').join(' ');}}
function rpA2hsStep(d){{if(d>0&&rpA2hsI===RP_A2HS.length-1){{rpA2hsDone();return;}}rpA2hsI=Math.min(RP_A2HS.length-1,Math.max(0,rpA2hsI+d));rpA2hsRender();}}
function rpA2hsDone(){{localStorage.setItem('rp_a2hs_v1','1');document.getElementById('rpA2hs').style.display='none';}}
function rpMaybeA2HS(){{if(RP_STANDALONE||RP_MOB===false)return;if(localStorage.getItem('rp_a2hs_v1'))return;
 rpA2hsRender();document.getElementById('rpA2hs').style.display='flex';}}
const RP_BAT='<svg width="12" height="12" viewBox="0 0 24 24" style="vertical-align:-2px;margin:0 3px 0 1px"><g transform="rotate(45 12 12)" fill="#e8b93c"><rect x="10.3" y="1.2" width="3.4" height="12" rx="1.7"/><rect x="11.1" y="12.8" width="1.8" height="7.4" rx="0.9"/><circle cx="12" cy="21.6" r="1.9"/></g></svg>';
function rpFeedStatusTxt(F){{ /* worker-composed canonical moment -> strip status text; a stale clock never wears live (period-only) */
 const gv=function(k){{return (F[k]&&F[k].value!=null)?F[k].value:null;}};
 const clk=gv('clock'),per=gv('period');
 let t='';
 if(clk&&!(F.clock&&F.clock.stale))t=clk;
 if(per&&per!=='FINAL'){{const pn=parseInt(per,10);const po=isNaN(pn)?String(per):(pn===1?'1st':pn===2?'2nd':pn===3?'3rd':pn===4?'4th':(pn===5?'OT':(pn-4)+'OT'));t=t?(t+' - '+po):po;}}
 if(!t){{const dv=gv('detail');if(dv)t=rpPT(dv);}}
 return t;}}
function rpMomentOf(t){{ /* 'm:ss - 3rd' | '3rd' | '2:41 - OT' | '2OT' -> moment parts; null = transitional detail text (not comparable) */
 const m=/^(?:(\d+):(\d\d) - )?(?:(\d+)(?:st|nd|rd|th)(?:\s+(?:quarter|qtr|q|half|period))?|(\d*)OT)$/i.exec(t||''); /* production text forms: '3rd', '3rd Quarter', '1st Half', 'OT' */

 if(!m)return null;
 return {{per:(m[3]!=null)?+m[3]:5+(m[4]?+m[4]-1:0),clk:(m[1]!=null)?(+m[1])*60+(+m[2]):null}};}}
function rpMomentOK(cur,nxt){{ /* cross-lane moment monotonicity: the displayed moment never regresses - period never rewinds; within a period the clock only runs down */
 const a=rpMomentOf(cur),b=rpMomentOf(nxt);
 if(!a||!b)return true;
 if(b.per!==a.per)return b.per>a.per;
 if(a.clk!=null&&b.clk!=null)return b.clk<=a.clk;
 return true;}}
function rpLsEnrichEspn(_pk,_f,_seq){{ /* degradation lane when the worker feed cannot answer: summary fetch + client arbiter */
 fetch('https://site.api.espn.com/apis/site/v2/sports/'+_pk.dataset.espn+'/summary?event='+_f.eid+'&t='+Date.now()).then(r=>r.json()).then(function(sj){{
  if(_seq!==window.__rpLsSeq)return;
  const sc2=(((sj.header||{{}}).competitions)||[])[0]||{{}};const st2=(sc2.status||{{}}).type||{{}};
  if(st2.state!=='in')return;
  if((+(_pk.dataset.lsrank||0))>1)return;
  const _st2x=rpStatusText(_pk,sj,st2);
  if(!_st2x)return;  /* never blank a live strip with an empty summary status */
  if(_pk.__lsLast&&_pk.__lsLast.arb&&rpMomentOf(_pk.__lsLast.st)&&!rpMomentOf(_st2x))return;  /* an answer without a comparable moment never displaces a formed one */
  if(_pk.__lsLast&&_pk.__lsLast.arb&&_pk.__lsLast.state==='in'&&!rpMomentOK(_pk.__lsLast.st,_st2x))return;  /* stale lane answer: the displayed moment never rewinds */
  const _fa=(_pk.__lsLast&&_pk.__lsLast.state==='in')?Math.max(_f.as,_pk.__lsLast.as):_f.as,_fh=(_pk.__lsLast&&_pk.__lsLast.state==='in')?Math.max(_f.hs,_pk.__lsLast.hs):_f.hs;
  const _nf={{a:_f.a,h:_f.h,as:_fa,hs:_fh,st:_st2x,state:'in',arb:true}};  /* per-side canonical floor - lane takeover never lowers displayed scores */
_pk.__lsArbTs=Date.now();const _e4=_pk.querySelector('[data-ls]');if(_e4)_e4.style.opacity='';_pk.__lsLast=_nf;rpLsRender(_pk,_nf);
 }}).catch(()=>{{}});}}
function rpGrade(mk,side,line,as,hs){{  /* spread/total final verdict 'W'|'L'|'P', or null = no verdict: totals grade the combined score against the line, spreads the pick-side margin plus the line, an exact landing pushes */
 as=+as;hs=+hs;if(!isFinite(as)||!isFinite(hs))return null;
 const ln=parseFloat(line);if(!isFinite(ln))return null;
 if(mk==='total'){{if(side!=='over'&&side!=='under')return null;const t=as+hs;if(t===ln)return 'P';return ((side==='over')===(t>ln))?'W':'L';}}
 if(mk==='spread'){{if(side!=='away'&&side!=='home')return null;const m=((side==='away')?(as-hs):(hs-as))+ln;if(m===0)return 'P';return m>0?'W':'L';}}
 return null;}}
function rpLsRender(pk,g){{const el=pk.querySelector('[data-ls]');if(!el)return;
 if(!g||g.state==='pre'){{el.className='ls';el.innerHTML='';return;}}
 if(g.state==='post'){{const side=pk.dataset.side||'away',mk=pk.dataset.market||'ml';
  const v=(mk==='ml')?((g.w?((side==='away')?(g.w==='a'):(g.w==='h')):((side==='away')?(g.as>g.hs):(g.hs>g.as)))?'W':'L'):((typeof rpGrade==='function')?rpGrade(mk,side,pk.dataset.line,g.as,g.hs):null);  /* K19: winner-flag verdict (MMA) beats the score read - a 0-0 fight is not a home loss by default; the flag only grades a moneyline */
  const sc=g.a+' '+g.as+' - '+g.h+' '+g.hs+' Final';
  if(!v){{el.className='ls on fin';el.innerHTML=(g.w&&!(g.as||g.hs))?(g.st||'Final'):sc;return;}}  /* market the page cannot grade (prop, missing line): the final shows, a verdict never does */
  el.className='ls on '+(v==='W'?'won':(v==='L'?'lost':'push'));
  el.innerHTML=(g.w&&!(g.as||g.hs))?('<b>'+v+'</b> &middot; '+(g.st||'Final')):('<b>'+v+'</b> &middot; '+sc);return;}}  /* K19: no fake 0-0 score on flag verdicts */
 el.className='ls on';
 const ba=(g.bat==='a')?RP_BAT:'',bh=(g.bat==='h')?RP_BAT:'';
 el.innerHTML=(g.state==='in'?'<span class="dot"></span>':'')+ba+g.a+' '+g.as+' - '+bh+g.h+' '+g.hs+' &middot; '+g.st;}}
async function rpLsTick(){{const picks=[...document.querySelectorAll('.pick[data-away],.cxleg[data-away]')].filter(x=>x.dataset.away);if(!picks.length)return;
 const _seq=(window.__rpLsSeq=(window.__rpLsSeq||0)+1);  /* swarm 16: overlapping ticks - a response from an older tick NEVER writes */
 const mlb=picks.filter(x=>(x.dataset.espn||'')==='baseball/mlb');
 // class fix (9/25 Astros lapse): gamePk-keyed rows hit the per-game feed directly; a lookup
 // miss NEVER blanks a row that was live - it dims and keeps last-good until a good tick lands.
 const rpMlbMiss=pk=>{{window.__rpMissN=(window.__rpMissN||0)+1;const el=pk.querySelector('[data-ls]');if(el&&el.dataset.live==='1'){{el.style.opacity='.55';return;}}rpLsRender(pk,null);}};
 const rpLsMiss=pk=>{{const el=pk.querySelector('[data-ls]');if(el&&(el.dataset.live==='1'||pk.__lsLast)){{el.style.opacity='.55';return;}}rpLsRender(pk,null);}};  /* swarm 11: ESPN lane matches the MLB lane - a board miss DIMS last-good, never erases it */
 const rpLsRank={{pre:0,in:1,post:2}};
 const rpMlbGame=(pk,ls,st,aab,hab)=>{{window.__rpMissN=0;
  const KNOWN=['Scheduled','Pre-Game','Warmup','In Progress','Final','Game Over','Delayed','Delayed Start','Postponed','Suspended','Completed Early','Called'];
  if(KNOWN.indexOf(st)<0){{rpMlbMiss(pk);return;}}
  const inn=(st==='In Progress')?((ls.inningState||'')+' '+(ls.currentInningOrdinal||'')).trim():st;
  const el=pk.querySelector('[data-ls]');if(el){{el.style.opacity='';el.dataset.live=(st==='In Progress')?'1':'';}}
  rpLsRender(pk,{{a:aab,h:hab,as:((ls.teams||{{}}).away||{{}}).runs||0,hs:((ls.teams||{{}}).home||{{}}).runs||0,
   bat:st==='In Progress'?((ls.inningState==='Top'||ls.inningState==='End')?'a':'h'):null,
   st:inn,state:st==='In Progress'?'in':(st==='Final'||st==='Game Over')?'post':'pre'}});if(st==='Final'||st==='Game Over')rpRecLive();}};
 if(mlb.length){{
  const keyed=mlb.filter(x=>x.dataset.gpk),unkeyed=mlb.filter(x=>!x.dataset.gpk);
  const cache={{}};
  keyed.forEach(pk=>{{(async()=>{{
   const k=pk.dataset.gpk;
   try{{
    if(!cache[k]){{const r=await fetch('https://statsapi.mlb.com/api/v1.1/game/'+k+'/feed/live?fields=liveData,linescore,teams,away,home,runs,currentInningOrdinal,inningState,gameData,status,detailedState&t='+Date.now());if(!r.ok)throw new Error('feed');cache[k]=await r.json();}}
    if(_seq!==window.__rpLsSeq)return;  /* swarm 16 */
    const j=cache[k];const ls=(j.liveData||{{}}).linescore||{{}};const st=((j.gameData||{{}}).status||{{}}).detailedState||'';
    if(!st){{rpMlbMiss(pk);return;}}
    rpMlbGame(pk,ls,st,pk.dataset.aab||pk.dataset.away.split(' ').map(w=>w[0]).join('').slice(0,3).toUpperCase(),pk.dataset.hab||pk.dataset.home.split(' ').map(w=>w[0]).join('').slice(0,3).toUpperCase());
   }}catch(e){{rpMlbMiss(pk);}}}})();}});
  // J-101 class fix: unkeyed rows NEVER stamp. The old teams-only fallback matched a PRIOR date's
  // completed game (same teams) and stamped its Final onto an unplayed pick. Keyed gamePk binding only.
 }}
 const byLg={{}};picks.filter(x=>x.dataset.espn).forEach(x=>{{(byLg[x.dataset.espn]=byLg[x.dataset.espn]||[]).push(x);}});
 for(const lg of Object.keys(byLg)){{try{{
  const _u='https://site.api.espn.com/apis/site/v2/sports/'+lg+'/scoreboard?cb='+Date.now()+(lg==='football/college-football'?'&groups=80&limit=400':'');
  const d=await (await fetch(_u)).json();
  if(_seq!==window.__rpLsSeq)return;  /* a delayed older board dies here */
  if(d&&Array.isArray(d.events)){{window.__rpEspnOk=Date.now();}}  /* three-way verdict (Matrix outcome_truth Sep 26): TSB stamps ok ONLY when named fields parse - an error body or shape change is UNKNOWN and never stamps */
  // J-101 class fix: strict event-id binding - a row stamps ONLY when its own event (data-eid) is on the board.
  byLg[lg].forEach(pk=>{{let found=null;const want=pk.dataset.eid||'';const _isMlb=pk.dataset.espn==='baseball/mlb';
   if(!want){{if(!_isMlb)rpLsRender(pk,null);return;}}
   (d.events||[]).forEach(e=>{{if(e.id!==want)return;
    /* K19 (9/30 QA, Abushaar class): rows carrying data-comp (MMA) bind their FIGHT inside the
       card event - competitions[0] is whatever fight leads the card, not the pick's. And MMA
       has no score: the verdict comes from the competitor winner flag, never a 0-0 read. */
    const _comps=e.competitions||[];const _cp=(pk.dataset.comp&&_comps.length)?(_comps.find(c=>String(c.id)===String(pk.dataset.comp))||_comps[0]):_comps[0];
    if(!_cp)return;
    const cs=_cp.competitors||[];
    const aw=cs.find(c=>c.homeAway==='away')||cs.find(c=>((c.athlete||{{}}).displayName||'')===(pk.dataset.away||'')),hm=cs.find(c=>c.homeAway==='home')||cs.find(c=>((c.athlete||{{}}).displayName||'')===(pk.dataset.home||''));if(!aw||!hm)return;  /* K19b (9/30 serve-verify): real ESPN MMA competitors carry NO homeAway - athletes resolve by name vs the row's data-away/data-home */
    const _cst=(_cp.status&&_cp.status.type)||e.status.type;
    found={{a:(aw.team&&aw.team.abbreviation)||((aw.athlete&&aw.athlete.shortName)||''),h:(hm.team&&hm.team.abbreviation)||((hm.athlete&&hm.athlete.shortName)||''),as:+aw.score||0,hs:+hm.score||0,st:_cst.shortDetail,state:_cst.state,w:hm.winner===true?'h':(aw.winner===true?'a':'')}};}});
   if(!_isMlb){{
    if(!found){{rpLsMiss(pk);}}
    else{{const nr=rpLsRank[found.state]||0,pr=+(pk.dataset.lsrank||0);
     {{if(pk.__lsLast&&pk.__lsLast.arb&&found.state==='in'&&pk.__lsLast.state==='in'){{
   /* canonical-hold: once an arbiter lane (worker feed or summary arbiter) owns the live render, the raw board advances
      SCORES ONLY, per-side monotonic - its low-resolution status text never overwrites the canonical moment.
      Evaluated on EVERY live board tick under arb ownership, advance or regress: the carried-state dim never depends on the board moving. */
   const _mg={{a:found.a,h:found.h,as:Math.max(found.as,pk.__lsLast.as),hs:Math.max(found.hs,pk.__lsLast.hs),st:pk.__lsLast.st,state:'in',arb:true}};
   pk.__lsLast=_mg;pk.dataset.lsrank=nr;const _e=pk.querySelector('[data-ls]');
   if(_e)_e.style.opacity=(Date.now()-(pk.__lsArbTs||0)>60000)?'.55':'';
   rpLsRender(pk,_mg);
  }}else if((nr>=pr||!pk.__lsLast)&&!(pk.__lsLast&&pk.__lsLast.state==='in'&&found.state==='in'&&(found.as+found.hs)<(pk.__lsLast.as+pk.__lsLast.hs))){{pk.__lsLast=found;pk.dataset.lsrank=nr;const _e=pk.querySelector('[data-ls]');if(_e)_e.style.opacity='';rpLsRender(pk,found);if(found.state==='post')rpRecLive();}}}}  /* swarm 16: same-state boards also monotonic on progress - 17-21 never rewrites to 10-14 */  /* swarm 11: monotonic pre->in->post - a stale pre-board never rolls state BACKWARD; last-good snapshot held */
    }}}}
   /* odds + clock ride the 2s score tick (his Sep 26 instant spec): odds from the same scoreboard payload
      (zero extra fetches); one summary fetch per LIVE pick arbitrates the strip clock against advancing plays */
   /* attribution root fix Sep 26 (swamp catch, his rule): the scoreboard's odds payload is a DraftKings quote -
      writing it into a[data-book="TSB"] labeled DK's number as theScore and poisoned the canonical record.
      Chips render ONLY from their own attributed record (own-platform ticks: rpPolyTick) or stay at snapshot. */
   if(found&&found.state==='in'){{(function(_pk,_f){{
    fetch('https://api.rix-picks.com/feed/game/'+_f.eid+'?league='+encodeURIComponent(_pk.dataset.espn)+'&t='+Date.now()).then(r=>r.json()).then(function(fj){{
     if(_seq!==window.__rpLsSeq)return;
     if(!fj||!fj.fields){{rpLsEnrichEspn(_pk,_f,_seq);return;}}  /* worker feed cannot answer: degradation lane, never worse than the pre-feed path */
     const F=fj.fields;const stv=(F.state&&F.state.value)||fj.state||'';
     if(stv!=='in')return;  /* monotonic: a non-live feed never rewrites the live render; post lands via the board branch */
     const _staleFld=['scoreAway','scoreHome','clock','period','state','detail'].some(function(k){{return F[k]&&F[k].stale===true;}});
     if(fj.allDown===true||_staleFld){{rpLsEnrichEspn(_pk,_f,_seq);return;}}  /* stale worker answer (total upstream outage or aged fields): must never restamp apparent liveness or clear the dim - the degradation lane arbitrates, else the hold+dim path keeps last good (outage doctrine) */
     if((+(_pk.dataset.lsrank||0))>1)return;
     const sa=(F.scoreAway&&F.scoreAway.value!=null&&!isNaN(+F.scoreAway.value))?+F.scoreAway.value:null;
     const sh=(F.scoreHome&&F.scoreHome.value!=null&&!isNaN(+F.scoreHome.value))?+F.scoreHome.value:null;
     const _st=rpFeedStatusTxt(F)||_f.st;
     if(_pk.__lsLast&&_pk.__lsLast.arb&&_pk.__lsLast.state==='in'&&!rpMomentOK(_pk.__lsLast.st,_st))return;  /* stale lane answer: the displayed moment never rewinds */
     const _fa=(_pk.__lsLast&&_pk.__lsLast.state==='in')?Math.max(_f.as,_pk.__lsLast.as):_f.as,_fh=(_pk.__lsLast&&_pk.__lsLast.state==='in')?Math.max(_f.hs,_pk.__lsLast.hs):_f.hs;
     const _nf={{a:_f.a,h:_f.h,as:(sa!=null&&sa>=_fa)?sa:_fa,hs:(sh!=null&&sh>=_fh)?sh:_fh,st:_st,state:'in',arb:true}};  /* canonical arbitrated scores - the wrong-score class (raw-board behind-read) cannot surface on the index; per-side floor = the board snapshot */
     _pk.__lsArbTs=Date.now();const _e3=_pk.querySelector('[data-ls]');if(_e3)_e3.style.opacity='';_pk.__lsLast=_nf;rpLsRender(_pk,_nf);
    }}).catch(()=>{{rpLsEnrichEspn(_pk,_f,_seq);}});
   }})(pk,Object.assign({{eid:want}},found));}}
  }});}}catch(e){{}}}}
}}
function rpCxLive(){{const legs=[...document.querySelectorAll('.cxleg')];const el=document.getElementById('rpCxLive');if(!el||!legs.length)return;
 let w=0,l=0,p=0,u=0,live=0;
 legs.forEach(x=>{{const sp=x.querySelector('[data-ls]');if(!sp)return;
  if(sp.classList.contains('won'))w++;else if(sp.classList.contains('lost'))l++;else if(sp.classList.contains('push'))p++;else if(sp.classList.contains('fin'))u++;else if(sp.classList.contains('on'))live++;}});
 if(!w&&!l&&!p&&!u&&!live){{el.style.display='none';return;}}
 el.style.display='';
 if(l>0){{el.innerHTML='<span style="color:#e5484d;font-weight:700">Combo dead</span> - '+w+' of '+legs.length+' legs home';return;}}
 if(w===legs.length){{el.innerHTML='<span style="color:#3ecf6f;font-weight:700">Combo cashed</span> - all '+legs.length+' legs home';return;}}
 if(w+p===legs.length){{el.innerHTML=w?('<span style="color:#3ecf6f;font-weight:700">Combo cashed</span> - '+w+' of '+legs.length+' legs home, '+p+' push'):'<span style="color:#8a8f98;font-weight:700">Combo push</span> - every leg pushed';return;}}  /* a pushed leg drops out of the combo; it is never counted home */
 el.textContent=w+' of '+legs.length+' legs home'+(p?' \u00b7 '+p+' push':'')+(u?' \u00b7 '+u+' final, not graded here':'')+(live?' \u00b7 '+live+' live':'')+(legs.length-w-l-p-u-live>0?' \u00b7 '+(legs.length-w-l-p-u-live)+' upcoming':'');}}
let _rpRecLast=0;
async function rpRecLive(){{const rec=document.getElementById('rpRec');if(!rec)return;
 /* Live canonical record: hydrate from same-origin manifest.json - the ledger-verified served record written by record_final (one record, one source, every surface - main 9/27; the api.rix-picks.com/record worker is a stale mirror, keeper-side). 404/failure keeps baked last-build values: fail closed, never invent. Page finals are still NEVER added locally. */
 const _now=Date.now();
 if(_now-_rpRecLast>15000){{_rpRecLast=_now;
 try{{const r=await fetch('manifest.json?cb='+_now);if(r.ok){{const j=await r.json();const m=/^([0-9]+)-([0-9]+)/.exec((j&&j.record)||'');if(m){{rec.dataset.bw=m[1];rec.dataset.bl=m[2];const u0=document.getElementById('rpUnits');if(u0&&j.units_pl){{const up=parseFloat(String(j.units_pl).replace('u',''));if(!isNaN(up))u0.dataset.bu=up;}}}}}}}}catch(e){{}}}}
 const w=parseInt(rec.dataset.bw||'0'),l=parseInt(rec.dataset.bl||'0');
 rec.innerHTML='&rsquo;RixPicks Overall Record: '+w+'-'+l;
 const pct=document.getElementById('rpWlPct');if(pct&&(w+l)>0)pct.textContent='W/L: '+(window.rpPct?window.rpPct(w,l,1):(100*w/(w+l)).toFixed(1))+'%';
 const uEl=document.getElementById('rpUnits');if(uEl){{const u=parseFloat(uEl.dataset.bu||'0');uEl.textContent='Units: '+(u>=0?'+':'')+u.toFixed(2)+'u';}}
}}
function rpFinalsTop(){{document.querySelectorAll('.pick').forEach(function(pk){{
 var sp=pk.querySelector('[data-ls]');if(!sp)return;
 var done=sp.classList.contains('won')||sp.classList.contains('lost')||sp.classList.contains('push')||sp.classList.contains('fin');if(!done||pk.dataset.fin)return;
 pk.dataset.fin='1';
 var h=pk.previousElementSibling;while(h&&!h.classList.contains('lghead'))h=h.previousElementSibling;
 if(h&&h.parentNode===pk.parentNode)h.parentNode.insertBefore(pk,h.nextElementSibling);
 }});
}}
function rpRenumber(){{try{{
 let i=0;
 document.querySelectorAll('.pick').forEach(function(pk){{const n=pk.querySelector('.num');if(!n)return;i++;n.textContent=i+'.';}});
}}catch(e){{}}}}
document.addEventListener('click',function(e){{const pk=e.target.closest('.pick');if(!pk)return;if(e.target.closest('a,button,input,select,textarea,label'))return;const gl=pk.querySelector('.gamelink');if(gl){{e.preventDefault();location.assign(gl.getAttribute('href'));}}}});
let _rpCcLast=0;
function rpChatCounts(){{try{{
 const now=Date.now();if(now-_rpCcLast<60000)return;_rpCcLast=now;
 document.querySelectorAll('.pick[data-room]').forEach(function(pk){{
  const sp=pk.querySelector('[data-cc]');if(!sp)return;
  fetch('https://api.rix-picks.com/chat/'+pk.dataset.room).then(r=>r.json()).then(function(j){{sp.textContent=j.count>0?' '+j.count:'';}}).catch(()=>{{}});
 }});
}}catch(e){{}}}}
function rpLineShop(pk){{try{{
 const ip=function(a){{return a>0?100.0/(a+100):(-a)/((-a)+100.0);}};
 const prs=[];
 const ph0=rpPickPhase(pk);
 const pmkt=pk.dataset.market||'';
 [...pk.querySelectorAll('[data-book]')].filter(function(a){{return !a.querySelector('[data-book]');}}).forEach(function(a){{
  if(pmkt&&a.dataset.market!==pmkt)return;  /* sentinel Sep 26 (fail-closed): only chips WITH matching market identity enter the range */
  if(!rpSamePh(a,ph0))return;
  if(!rpMkt(a))return;  /* canonical-record-only (user 9/26 parity): the range is the pick's truth set - identical for every viewer; geo/routing/marker state never changes the math */
  if(a.offsetParent===null)return;  /* U-DATA-001 amendment: the range is computed over exactly the state-resolved VISIBLE set */
  const v=rpChipML(a);if(v===null)return;
  if(Math.abs(v)<=1500)prs.push(v);
 }});
 const el=pk.querySelector('.rplineshop');if(!el)return;
 /* his rule 9:43:53: EVERY pick gets the line, every time - agreement is a truth to render,
    never a reason to omit. Zero readable prices stays hidden (nothing truthful to show). */
 if(prs.length<1){{el.style.display='none';return;}}
 const best=Math.max.apply(null,prs),worst=Math.min.apply(null,prs);
 const edge=(ip(worst)-ip(best))*100;
 const _inplay=rpInPlay(pk);
 if(prs.length<2){{el.style.display='';el.textContent=(_inplay?'pre-game: ':'line shop: ')+(best>0?'+':'')+best+' - only one book priced';return;}}
 if(edge<0.05){{el.style.display='';el.textContent=(_inplay?'pre-game: ':'line shop: ')+(best>0?'+':'')+best+' at every book - no edge';return;}}
 el.style.display='';
 el.textContent=_inplay?('pre-game range: '+(worst>0?'+':'')+worst+' to '+(best>0?'+':'')+best):('line shop: '+(worst>0?'+':'')+worst+' to '+(best>0?'+':'')+best+' \u00b7 '+edge.toFixed(1)+'% edge at the best price');
}}catch(e){{}}}}
function rpAllLineShops(){{document.querySelectorAll('.pick').forEach(rpLineShop);}}
function rpStartTimes(){{const now=Date.now();document.querySelectorAll('.rpstart[data-commence]').forEach(function(el){{const t=Date.parse(el.dataset.commence);if(t&&now>=t)el.remove();}});}}
async function rpLsTickAll(){{await rpLsTick();rpFinalsTop();rpCxLive();rpRecLive();rpChatCounts();rpAllLineShops();}}
function rpLiveClock(d,j,st){{ /* panel auditor Sep 26: frozen status clock never wins over advancing plays; both frozen >4min = stale-as-live */
 const _acfg=(window.RP_SPORT_CLOCK||{{}})[d.dataset.espn];
 const _am=(_acfg&&window.rpFeedArb&&rpFeedArb.markerFromEspnSummary)?rpFeedArb.markerFromEspnSummary(j,_acfg):undefined;  /* ONE parser (arbiter v3.1) for every registry-clocked league - no field-extraction drift */
 if(_acfg&&_am===null)return '';  /* unknown/drift: no clock served, never guessed from prose */
 if(_am&&_am.negative)return '';  /* failed verdict (completed/not-started): status text carries the truth */
 const _fmt=function(v){{return (v==null)?'':(Math.floor(v/60)+':'+('0'+v%60).slice(-2));}};  /* regression hold Sep 26 (live NEB repro): arbiter raw fields are SECONDS - format m:ss at the display boundary; 0:00 is a valid clock, never ||-defaulted away */
 const s=_am?_fmt(_am.sClock):((st.displayClock||((st.shortDetail||'').match(/^\d+:\d+/)||[''])[0]||''));
 const pl=_am?[]:((((j.drives||{{}}).current||{{}}).plays)||j.plays||[]);
 const lp=_am?null:(pl.length?pl[pl.length-1]:null);
 const p=_am?_fmt(_am.pClock):(lp?(((lp.clock||{{}}).displayValue)||''):'');
 const nk=_am?(_am.playKey||''):(pl.length+'|'+(((j.drives||{{}}).previous)||[]).length+'|'+(lp?(lp.id||lp.text||''):''));
 const k=d.dataset.eid||'x';const W=window.__rpClk=window.__rpClk||{{}};const rec=W[k]=W[k]||{{s:'',sT:0,p:'',pT:0,n:'',nT:0}};
 const now=Date.now();
 if(s&&s!==rec.s){{rec.s=s;rec.sT=now;}}
 if(p&&p!==rec.p){{rec.p=p;rec.pT=now;}}
 if(nk!==rec.n){{rec.n=nk;rec.nT=now;}}
 rec.stale=(now-Math.max(rec.sT,rec.pT,rec.nT))>240000;
 if(rec.p&&rec.pT>rec.sT)return rec.p;
 if(rec.s&&rec.sT>rec.pT)return rec.s;
 const _sec=function(v){{const m=/^(\d+):(\d+)$/.exec(v||'');return m?(+m[1])*60+(+m[2]):null;}};
 const _ps=_sec(rec.p),_ss=_sec(rec.s);
 if(_ps!=null&&_ss!=null&&_ps<_ss&&(_ss-_ps)<=600)return rec.p;
 return rec.s||rec.p;
}}
function rpStatusText(d,j,st){{ /* tester Sep 26 presentation parity: EVERY clock on the page comes from the one arbiter */
 const rec=(window.__rpClk||{{}})[d.dataset.eid||'x']||{{}};
 const per=(st.shortDetail||'').replace(/^\d+:\d+\s*-\s*/,'');
 const c=rpLiveClock(d,j,st);
 if(rec.stale)return per;
 return c?(c+(per?' - '+per:'')):per;  /* regression hold Sep 26: an empty arbiter verdict NEVER falls back to unstripped shortDetail - its embedded clock is exactly what the verdict rejected */
}}
{fut_badge_js}async function rpFastLoop(){{try{{await rpLsTick();}}catch(e){{}}try{{rpPolyTick();}}catch(e){{}}
 try{{const _now=Date.now();[['POLY','__rpPolyOk',30000],['KAL','__rpKalOk',90000],['TSB','__rpEspnOk',30000]].forEach(function(pr){{const dim=(_now-(window[pr[1]]||0))>pr[2];document.querySelectorAll('[data-book="'+pr[0]+'"]').forEach(function(c){{c.style.opacity=dim?'.55':'';}});}});}}catch(e){{}}  /* honesty dims: stale source dims, stale never re-stamps; KAL threshold 90s matches its 60s pregame cadence (proxy route), others 30s */
 setTimeout(rpFastLoop,((window.__rpMissN||0)>=5)?5000:2000);}}
rpFastLoop();rpLsTickAll();rpStartTimes();setInterval(function(){{rpFinalsTop();rpCxLive();rpRecLive();rpChatCounts();rpAllBest();rpAllLineShops();rpStartTimes();}},30000);
function rpLocDismiss(){{const m=document.getElementById('rpModal');if(m)m.style.display='none';rpLSSet('rp_state_dismissed','1');window.__rpChip=null;}}
document.getElementById('rpModal').addEventListener('click',function(e){{if(e.target===this)rpLocDismiss();}});
function rpFreshState(){{try{{const st=rpLSGet('rp_state'),src=rpLSGet('rp_state_src'),ts=+(rpLSGet('rp_state_ts')||0);return (st&&src==='gps'&&ts&&Date.now()-ts<=12*3600*1000)?st:'';}}catch(e){{return '';}}}}  /* tester Sep 26: even the FIRST paint never exposes an expired jurisdiction */
/* storage goes through one guarded shim: when the browser refuses localStorage (cookies blocked, site data wiped mid-session) a tap still prompts for location, and a shared state is kept for this page's life in memory (never a guess - only what the share returned) */
var _rpMem={{}};
function rpLSGet(k){{try{{return localStorage.getItem(k);}}catch(e){{return Object.prototype.hasOwnProperty.call(_rpMem,k)?_rpMem[k]:null;}}}}
function rpLSSet(k,v){{try{{localStorage.setItem(k,v);}}catch(e){{_rpMem[k]=v;}}}}
function rpLSDel(k){{delete _rpMem[k];try{{localStorage.removeItem(k);}}catch(e){{}}}}
/* site data cleared while the page sat in another tab or in the back-forward cache: on return the footer label and the book chips follow storage again, so the next tap asks for location instead of trusting a stale in-page state */
function rpSyncState(){{try{{const f=rpFreshState();if(f!==(window.rpSt||''))rpFilter(f);rpLabel();}}catch(e){{}}}}
window.addEventListener('pageshow',function(e){{if(e&&e.persisted)rpSyncState();}});
document.addEventListener('visibilitychange',function(){{if(!document.hidden)rpSyncState();}});
var _rpFs=rpFreshState();rpFilter(_rpFs);rpResolveState();  /* QA HIGH (two audits, relayed 12:08): no auto-prompt on load - location is requested ONLY on market-link taps (rpRoute) or the footer link; the prompt itself carries a Not now close */
function rpResolveState(){{try{{  /* his rule Sep 26 1:52 PM: ONLY shared location resolves state - no IP guess, no manual, no preview. Unverified = fail-closed PM set + location prompt on tap. */
 const saved=rpLSGet('rp_state'),src=rpLSGet('rp_state_src');
 /* freshness boundary (tester Sep 26): a saved GPS state expires after 12h - re-verify silently when
    location permission persists, fail closed (clear + prompt on tap) when it does not */
 const _sts=+(rpLSGet('rp_state_ts')||0);
 if(saved&&src==='gps'&&(!_sts||Date.now()-_sts>12*3600*1000)){{
  rpLSDel('rp_state');rpLSDel('rp_state_src');rpLabel();  /* tester re-gate Sep 26: expired state is CLEARED UP FRONT - taps fail closed until the async re-verify below lands a new fix */
 }}
 if(saved&&src!=='gps'){{const gps=rpLSGet('rp_state_gps');const gts=+(rpLSGet('rp_state_ts')||0);
  if(gps&&gts&&Date.now()-gts<=12*3600*1000){{rpLSSet('rp_state',gps);rpLSSet('rp_state_src','gps');rpLabel();}}  /* legacy promotion only with a FRESH stamp */
  else{{rpLSDel('rp_state');rpLSDel('rp_state_src');rpLSDel('rp_state_gps');rpLabel();}}  /* legacy unverified state cleared - fail closed */
 }}
 const apply=function(code){{if(code&&RP_CODES.indexOf(code)>=0){{rpLSSet('rp_state',code);rpLSSet('rp_state_src','gps');rpLSSet('rp_state_gps',code);rpLSSet('rp_state_ts',String(Date.now()));rpLabel();}}}};
 if(navigator.permissions&&navigator.geolocation){{
  navigator.permissions.query({{name:'geolocation'}}).then(function(p){{
   if(p.state==='granted'){{navigator.geolocation.getCurrentPosition(function(pos){{
    fetch('https://api.bigdatacloud.net/data/reverse-geocode-client?latitude='+pos.coords.latitude.toFixed(2)+'&longitude='+pos.coords.longitude.toFixed(2)+'&localityLanguage=en').then(r=>r.json()).then(function(j){{const code=(j.principalSubdivisionCode||'').split('-')[1]||'';if(code)apply(code);}}).catch(function(){{}});
   }},function(){{}},{{timeout:6000}});}}
  }}).catch(function(){{}});
 }}
}}catch(e){{}}}}
rpLabel(); /* state prompt fires only on outbound market taps - never gates score/game content (complaint-lens via main 9/26) */
const RP_BUILD='{{build_sha}}';
try{{fetch('https://api.rix-picks.com/beacon',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{page:'index',build:RP_BUILD,vw:innerWidth,vh:innerHeight,dpr:devicePixelRatio,ua:navigator.userAgent}}),keepalive:true}}).catch(()=>{{}});}}catch(e){{}}
window.addEventListener('pageshow',function(){{try{{
 if(sessionStorage.getItem('rp_reloaded')===RP_BUILD)return;
 fetch(location.pathname+'?cb='+Date.now(),{{cache:'no-store'}}).then(r=>r.text()).then(t=>{{
  const m=t.match(/RP_BUILD='([^']+)'/);
  const fresh=m?m[1]:null;
  if(fresh&&fresh!==RP_BUILD){{sessionStorage.setItem('rp_reloaded',fresh);location.replace(location.pathname+'?v='+fresh);}}
 }}).catch(()=>{{}});
}}catch(e){{}}}});
/* Pull-to-refresh (incl. Home Screen standalone) - user 9/24 10:40 PM */
(function(){{let y0=null;const el=document.getElementById('rpPull');
 window.addEventListener('touchstart',function(e){{if(window.scrollY<=0&&e.touches.length===1)y0=e.touches[0].clientY;}},{{passive:true}});
 window.addEventListener('touchmove',function(e){{if(y0===null)return;
  const d=e.touches[0].clientY-y0;
  if(d>12&&window.scrollY<=0){{el.style.transform='translateY('+Math.min(d/2.2,56)+'px)';el.dataset.armed=d>80?'1':'';el.innerHTML=d>80?'<span class="spin"></span>Release to refresh':'Pull to refresh';}}
 }},{{passive:true}});
 window.addEventListener('touchend',function(){{if(y0!==null&&el.dataset.armed==='1'){{el.innerHTML='<span class="spin"></span>Refreshing&hellip;';location.replace(location.pathname+'?r='+Date.now());return;}}el.style.transform='translateY(-100%)';y0=null;}},{{passive:true}});
}})();
/* Live odds - POLY chips (public gamma API, ~60s) + headline consensus (ESPN free feed, ~60s). No keys. */
function rpC2A(c){{c=+c;if(!(c>0&&c<100))return null;if(c===50)return 100;const v=c>50?c/(100-c)*100:(100-c)/c*100;const a=Math.round(v+1e-9);return c>50?(a===100?100:-a):a;}} function rpC2ML(c){{c=+c;const w=Math.round(c);if(!(w>0))return null;if(w>=100)return w+'c';const m=rpC2A(c);return (m==null||Math.abs(m)>1000)?w+'c':m;}}
function rpC2MLn(c){{c=+c;const w=Math.round(c);if(!(w>0)||w>=100)return null;return rpC2A(c);}}  /* numeric American - comparison math only, never display */
function rpMkt(a){{try{{const i=a.dataset.mr;if(i==null||typeof RP_MARKETS==='undefined')return null;return RP_MARKETS[+i]||null;}}catch(e){{}}return null;}}
function rpChipPh(a){{const r=rpMkt(a);return r?r.ph:null;}}
function rpChipML(a){{const r=rpMkt(a);if(r){{if(r.st!=='ok')return null;if(r.c!=null)return rpC2MLn(r.c);return r.ml;}}if(a.dataset&&a.dataset.cents){{return rpC2MLn(a.dataset.cents);}}const m=a.textContent.match(/([+-]\d+)/);return m?parseInt(m[1]):null;}}  /* canonical truth record first (Matrix design 9/26); text is never a computational source when a record exists */
function rpPickPhase(pk){{let ph=null;pk.querySelectorAll('[data-mr]').forEach(function(a){{if(ph)return;const r=rpMkt(a);if(r)ph=r.ph;}});return ph;}}
function rpSamePh(a,ph){{if(!ph)return true;const r=rpMkt(a);return !!r&&r.ph===ph;}}  /* fail-closed (main/swamp Sep 26): record-less chips (no phase provenance) never join star/range/combo comparisons */
function rpMLF(m){{return (typeof m==='string')?m:(m>0?'+':'')+m;}}
function rpCxLegAnchors(bk){{
 const out=[];
 document.querySelectorAll('.legs li[data-eid]').forEach(function(li){{
  const pk=document.querySelector('.pick[data-eid="'+li.dataset.eid+'"]');if(!pk)return;
  const a=pk.querySelector('a[data-cxleg="'+bk+'"]')||pk.querySelector('a[data-book="'+bk+'"]')||pk.querySelector(bk==='KAL'?'a[data-kalticker]':'a[data-polyslug]');
  if(a)out.push(a);
 }});
 return out;  /* swarm 9: legs bind by EVENT IDENTITY inside their own card - sitewide anchor counts can never mismatch */
}}
function rpCxUpdMl(bk){{
 const span=document.querySelector('#rpParlayChips [data-book="'+bk+'"]');if(!span)return;
 const cr=rpMkt(span);  /* inspector Sep 26: combo recomputes on every leg tick - leg records self-freeze at their own kickoff, product stays same-phase */
 const n=document.querySelectorAll('.legs li').length;if(!n)return;
 let d=1,cnt=0;
 rpCxLegAnchors(bk).forEach(function(a){{
  const lr=rpMkt(a);  /* no leg-phase gate: each record holds its phase-correct value (frozen at kickoff, live while pre-game) */
  const ml=rpChipML(a);if(ml===null)return;  /* record-first pricing - rendered text is never a source */
  cnt++;
  d*=ml>0?1+ml/100:1+100/Math.abs(ml);
 }});
 if(cnt!==n||d<=1)return;
 const ml2=d>=2?Math.round((d-1)*100):-Math.round(100/(d-1));
 if(cr){{cr.ml=ml2;cr.ts=Date.now();}}  /* canonical record write-through: display derives from the record, never the reverse */
 span.innerHTML=span.innerHTML.replace(/([+-]\d+)/,(ml2>0?'+':'')+ml2);
 rpCxStar();
}}
function rpCxUpd(bk){{
 const chip=document.getElementById('rpCx'+bk);if(!chip)return;
 const cr=rpMkt(chip);  /* inspector Sep 26: combo recomputes on every leg tick - leg records self-freeze at their own kickoff, product stays same-phase */
 const n=parseInt(chip.dataset.n||'0');if(!n)return;
 let d=1,cnt=0,dead=false;
 rpCxLegAnchors(bk).forEach(function(a){{
  if(a.id==='rpCxKAL'||a.id==='rpCxPOLY')return;
  if(a.dataset.won==='1'){{cnt++;return;}}
  if(a.dataset.lost==='1'){{cnt++;dead=true;return;}}
  const lr=rpMkt(a);  /* no leg-phase gate: each record holds its phase-correct value (frozen at kickoff, live while pre-game) */
  const ml=rpChipML(a);if(ml!==null){{d*=ml>0?1+ml/100:1+100/Math.abs(ml);cnt++;}}  /* combo American from the per-leg CARD AMERICANS (main 7:47 ruling): matches the manifest label, the static chip, the card photo and the social post; the raw-cents path yields a fighting value (+1304 vs +1306) */

 }});
 if(cnt!==n)return;
 if(dead){{rpCxStar();return;}}
 if(d<=1)return;
 const ml2=d>=2?Math.round((d-1)*100):-Math.round(100/(d-1));
 const cc=Math.round(100/d);
 const lbl=(ml2>0?'+':'')+ml2;  /* user Sep 26 12:58 PM: ALL chips American, PM combo chips included (supersedes both U-DISP-001 c1 and the old +/-1000 cents fallback) */
 if(cr){{cr.ml=ml2;delete cr.c;cr.ts=Date.now();}}  /* canonical record write-through: star/rank read the SAME American the chip shows (c cleared - cents no longer the combo source of truth) */
 chip.dataset.cents=cc;
 chip.innerHTML=chip.innerHTML.replace(/(KAL|POLY)( [+-]?\d+| \d+c)?/, bk+' '+lbl);
 rpCxStar();
}}
function rpCxStar(){{try{{
 const wrap=document.getElementById('rpParlayChips');if(!wrap)return;
 let best=null,bestV=-1e9;
 const ph0=(function(){{let ph=null;document.querySelectorAll('.cxleg').forEach(function(l){{if(rpInPlay(l))ph='last_pre_game';}});return ph;}})();
 wrap.querySelectorAll('[data-book]').forEach(function(a){{
  const vis=a.style.display!=='none';
  a.classList.remove('best');
  a.innerHTML=a.innerHTML.replace(/^\u2605 /,'');
  if(!vis||a.dataset.pmroute==='1')return;  /* F3 */
  if(!rpSamePh(a,ph0))return;
  const v=rpChipML(a);if(v===null)return;
  if(v>bestV){{bestV=v;best=a;}}
 }});
 if(best){{best.classList.add('best');best.innerHTML='\u2605 '+best.innerHTML;}}
}}catch(e){{}}}}
function rpPolyTick(){{try{{
 document.querySelectorAll('a[data-polyslug]').forEach(function(a){{
  if(!a.dataset.polyslug)return;
  const r0=rpMkt(a);if(r0&&r0.ph==='last_pre_game')return;  /* frozen phases never tick (phase = event status, not fetch time) */
  fetch('https://gamma-api.polymarket.com/events?slug='+a.dataset.polyslug+'&_='+Date.now()).then(r=>r.json()).then(function(ev){{
   if(!ev||!ev.length)return;const kw=(a.dataset.polykw||'').toLowerCase();const sub=a.dataset.polysub||'';
   let target=null,yn=false;
   (ev[0].markets||[]).forEach(function(m){{
    if(target)return;
    if(sub){{if(m.slug===sub)target=m;return;}}
    const q=String(m.question||'');if(q.indexOf(':')>=0)return;
    let oo=[];try{{oo=JSON.parse(m.outcomes||'[]');}}catch(e){{return;}}
    for(let k=0;k<oo.length;k++){{if(String(oo[k]).toLowerCase().indexOf(kw)>=0){{target=m;break;}}}}
   }});
   if(!target){{
    (ev[0].markets||[]).forEach(function(m){{
     if(target)return;
     const q=String(m.question||'').toLowerCase();
     if(q.indexOf('will ')===0&&q.indexOf(' win')>=0&&kw&&q.indexOf(kw)>=0){{target=m;yn=true;}}
    }});
   }}
   if(!target)return;
   let outs=[],pr=[];try{{outs=JSON.parse(target.outcomes||'[]');pr=JSON.parse(target.outcomePrices||'[]');}}catch(e){{return;}}
   window.__rpPolyOk=Date.now();  /* regression gate Sep 26: stamp BEFORE the outcome loop - old site sat after an unconditional return and never ran */
   if(yn&&outs.length===2&&outs[0]==='Yes'&&pr[0]!=null){{outs=[kw];pr=[pr[0]];}}
   for(let i=0;i<outs.length;i++){{if(kw&&String(outs[i]).toLowerCase().indexOf(kw)>=0&&pr[i]!=null){{
    const c=Math.round(parseFloat(pr[i])*100);
    if(target.closed&&c>=99){{a.dataset.won='1';a.dataset.lost='';rpCxUpd('POLY');return;}}
    if(target.closed&&c<=1){{a.dataset.lost='1';a.dataset.won='';rpCxUpd('POLY');return;}}
    if(c>0&&c<100){{a.dataset.won='';a.dataset.lost='';
     const pk=a.closest('.pick');
     if(!(pk&&rpInPlay(pk))){{a.dataset.cents=c;if(r0){{r0.c=c;r0.ts=Date.now();}}a.innerHTML=a.innerHTML.replace(/POLY( [+-]?\d+| \d+c| \u2713| \u2717)?/,'POLY '+rpMLF(rpC2ML(c)));}}rpCxUpd('POLY');rpQuoteMut(pk);  /* tester Sep 26: POLY tick recomputes too */
}}
    return;
   }}}}
  }}).catch(()=>{{}});
 }});
}}catch(e){{}}}}
function rpQuoteMut(pk){{if(!pk)return;rpBestStar(pk);rpLineShop(pk);}}  /* ONE shared derivation (tester Sep 26 index tick defect): every canonical price change - KAL, POLY, ESPN - recomputes range AND star on the affected pick in the same callback; range hides itself when prices converge */
/* header .odds = locked entry price, FROZEN on every surface (tester ruling Sep 26): no ticker and no refresh ever writes .pick .odds - live market lives in chips + range only */
/* rpEspnTick RETIRED Sep 26 (his instant spec): odds ride the 2s rpLsTick scoreboard pass - zero extra fetches */
/* C-3: no client Kalshi tick. Kalshi chips wear the price this build read (data-cents, the label); rpPageRefresh swaps it from
   the rebuilt page on this origin. The old tick read each market through an anonymous third-party relay and wrote its answer into the chip. */
window.__rpPolyOk=window.__rpKalOk=window.__rpEspnOk=Date.now();
rpPolyTick();
// sportsbook prices ride the 15-min Action rebuild (refresh.sh): pull the rebuilt page and swap
// book chip prices + combo price spans in place. KAL/POLY stay on the 60s tick above.
function rpPageRefresh(){{try{{
 fetch(location.pathname+'?r='+Date.now(),{{cache:'no-store'}}).then(function(r){{return r.ok?r.text():null;}}).then(function(t){{
  if(!t)return;  /* swamp Sep 27 re-test (1b): a failed/empty fetch skips the cycle silently - a transient CDN error page must never parse as an empty card and force a reload loop */
  const _mm=t.match(/let RP_MARKETS=(\[.*?\]);/);if(!_mm)return;  /* not a built page (malformed/short/error HTML) - skip the cycle, never reload */
  const doc=new DOMParser().parseFromString(t,'text/html');
  /* J-107 (Sep 26): bind by stable pick key (data-gpk, else data-room), never DOM position -
     rpFinalsTop reorders the live DOM, so index-mapping sprayed another game's prices onto
     the wrong pick with the wrong link. Price and href/data-sb update together. */
  const nmap={{}};
  doc.querySelectorAll('.pick').forEach(function(np){{
   const k=(np.dataset.gpk||'')+'@'+(np.dataset.room||'');
   if(k==='@')return;  /* no stable key - never guess */
   if(nmap[k]){{console.warn('rpRefresh duplicate key',k);nmap[k]=null;}}else{{nmap[k]=np;}}  /* collision: bind neither, never overwrite */
  }});
  /* swamp Sep 27 (pre-deploy): a tab left open across a card rollover must not keep showing the
     old card - if the stable pick-key set (gpk@room) or the slate date label differs between the
     live DOM and the fetched page, force a full reload BEFORE any merge/record reuse. */
  const curKeys=[...document.querySelectorAll('.pick')].map(function(x){{return (x.dataset.gpk||'')+'@'+(x.dataset.room||'');}}).filter(function(k){{return k!=='@';}}).sort().join('|');
  const newKeys=[...doc.querySelectorAll('.pick')].map(function(x){{return (x.dataset.gpk||'')+'@'+(x.dataset.room||'');}}).filter(function(k){{return k!=='@';}}).sort().join('|');
  if(curKeys!==newKeys){{(window.rpReload||location.reload.bind(location))();return;}}
  const cd0=document.querySelector('.status,.rpdate'),nd0=doc.querySelector('.status,.rpdate');
  if(cd0&&nd0&&cd0.textContent.trim()!==nd0.textContent.trim()){{var cp=Date.parse(cd0.textContent.trim().replace(/^[A-Za-z]+,\s*/,"")+" "+new Date().getFullYear()),np=Date.parse(nd0.textContent.trim().replace(/^[A-Za-z]+,\s*/,"")+" "+new Date().getFullYear());if(isFinite(cp)&&isFinite(np)&&np>cp){{(window.rpReload||location.reload.bind(location))();return;}}}}
  /* Sep 26 (data auditor): same membership rule for the combo row - a combo chip added/removed
     between builds forces a full reload, same as per-pick chips. */
  const ccmb=document.getElementById('rpParlayChips'),ncx=doc.getElementById('rpParlayChips');
  if(ccmb&&ncx){{
   const c1=[...ccmb.querySelectorAll('[data-book]')].map(a=>a.dataset.book).sort().join(',');
   const c2=[...ncx.querySelectorAll('[data-book]')].map(a=>a.dataset.book).sort().join(',');
   if(c1!==c2){{(window.rpReload||location.reload.bind(location))();return;}}
  }}
  /* swamp Sep 27 re-test (1a): per-pick chip membership validated in a pre-scan, and the canonical
     RP_MARKETS record swaps ONLY after every mismatch guard passes - no interval where an old tab
     wears the new card's markets before reload fires. */
  const rpSig=function(root){{return [...root.querySelectorAll('[data-book]')].map(a=>a.dataset.book+(a.dataset.template?':t':'')).sort().join(',');}};
  let memBad=false;
  document.querySelectorAll('.pick').forEach(function(pk){{
   const k=(pk.dataset.gpk||'')+'@'+(pk.dataset.room||'');const np=nmap[k];if(!np)return;  /* null = absent or collided */
   if(rpSig(pk)!==rpSig(np))memBad=true;
  }});
  if(memBad){{(window.rpReload||location.reload.bind(location))();return;}}
  try{{RP_MARKETS=JSON.parse(_mm[1]);}}catch(e){{}}  /* canonical records travel with the rebuilt page - refresh never desyncs display from truth */
  document.querySelectorAll('.pick').forEach(function(pk){{
   const k=(pk.dataset.gpk||'')+'@'+(pk.dataset.room||'');const np=nmap[k];if(!np)return;  /* null = absent or collided */
   /* Sep 26 (hunter #10): data-only refresh can never ADD a newly verified chip or REMOVE a retired
      one - a membership change between served and new build forces a full reload instead. */
   /* Sep 26 refresh-loop fix: membership = [data-book] ANY tag + template status. rpTapify turns
      template spans into anchors once state is known; tag alone is not membership, so an upgraded
      live DOM vs a fresh static build must compare equal. A real add/retire/kind-change still reloads. */
   const curB=rpSig(pk),newB=rpSig(np);
   if(curB!==newB){{(window.rpReload||location.reload.bind(location))();return;}}
   pk.querySelectorAll('[data-book]').forEach(function(a){{
    const b=a.dataset.book;
    /* any-tag counterpart: priced spans reprice too (state unknown); an upgraded anchor reprices
       from its static span counterpart (state known). Label + record attrs travel as one unit
       (canonical record, Sep 26) - display and truth never desync. */
    const na=np.querySelector('[data-book="'+b+'"]');if(!na)return;
    if(!na.textContent.match(/([+-]\d+|\d+c)/)){{  /* tester Sep 26 re-hold: priced->unpriced is a FIRST-CLASS transition - quote, route and record come OFF atomically; a stale price never lingers tappable */
     a.innerHTML=na.innerHTML;a.classList.add('rpunpriced');
     if(na.dataset.cents)a.dataset.cents=na.dataset.cents;else delete a.dataset.cents;
     if(na.dataset.mr)a.dataset.mr=na.dataset.mr;else delete a.dataset.mr;
     if(a.tagName==='A'){{const sp=document.createElement('span');for(const at of a.attributes)sp.setAttribute(at.name,at.value);sp.innerHTML=a.innerHTML;sp.classList.add('rpnontap');sp.removeAttribute('href');sp.removeAttribute('onclick');sp.removeAttribute('target');sp.removeAttribute('rel');a.replaceWith(sp);}}
     return;
    }}
    a.classList.remove('rpunpriced');
    a.innerHTML=na.innerHTML;
    if(na.dataset.cents)a.dataset.cents=na.dataset.cents;else delete a.dataset.cents;
    if(na.dataset.mr)a.dataset.mr=na.dataset.mr;else delete a.dataset.mr;
    if(na.dataset.sbt){{  /* template chip: price and templated destination travel together; never a homepage route */
     if(a.tagName==='A'){{a.dataset.sb=na.dataset.sbt;if(window.rpSt)a.href=na.dataset.sbt.replaceAll('{{state}}',window.rpSt.toLowerCase());}}
     else a.dataset.sbt=na.dataset.sbt;
    }}else{{
     if(a.tagName==='A'&&na.getAttribute('href')){{a.setAttribute('data-href',na.getAttribute('href'));if(window.rpSt)a.href=na.href;}}  /* C-4.5: no venue href before a state */
     if(na.dataset.sb)a.dataset.sb=na.dataset.sb;
    }}
   }});
   rpBestStar(pk);
  }});
  const cc=document.getElementById('rpParlayChips');const nc=doc.getElementById('rpParlayChips');
  if(cc&&nc){{cc.querySelectorAll('[data-book]').forEach(function(s){{
   const b=s.dataset.book;
   const ns=nc.querySelector('[data-book="'+b+'"]');
   if(ns){{if(ns.textContent.match(/([+-]\d+|\d+c)/)){{s.classList.remove('rpunpriced');s.innerHTML=ns.innerHTML;if(ns.dataset.cents)s.dataset.cents=ns.dataset.cents;else delete s.dataset.cents;if(ns.dataset.mr)s.dataset.mr=ns.dataset.mr;else delete s.dataset.mr;
    if(ns.dataset.sbt){{if(s.tagName==='A'){{s.dataset.sb=ns.dataset.sbt;if(window.rpSt)s.href=ns.dataset.sbt.replaceAll('{{state}}',window.rpSt.toLowerCase());}}else s.dataset.sbt=ns.dataset.sbt;}}
    else{{if(s.tagName==='A'&&ns.getAttribute('href')){{s.setAttribute('data-href',ns.getAttribute('href'));if(window.rpSt)s.href=ns.href;}}if(ns.dataset.sb)s.dataset.sb=ns.dataset.sb;}}
    if(ns.dataset.pm)s.dataset.pm=ns.dataset.pm;}}
    else{{s.innerHTML=ns.innerHTML;s.classList.add('rpunpriced');if(ns.dataset.mr)s.dataset.mr=ns.dataset.mr;else delete s.dataset.mr;if(ns.dataset.cents)s.dataset.cents=ns.dataset.cents;else delete s.dataset.cents;if(s.tagName==='A'){{const sp2=document.createElement('span');for(const at2 of s.attributes)sp2.setAttribute(at2.name,at2.value);sp2.innerHTML=s.innerHTML;sp2.classList.add('rpnontap');sp2.removeAttribute('href');sp2.removeAttribute('onclick');sp2.removeAttribute('target');sp2.removeAttribute('rel');s.replaceWith(sp2);}}}}}}  /* Sep 26: destination travels with price - no stale parlay links; template chips swap data-sbt/data-sb, never a homepage route */
  }});rpCxStar();}}
 }}).catch(()=>{{}});
}}catch(e){{}}}}
setInterval(rpPageRefresh,60000);
</script>
<script src="myprofile.js?v={{build_sha}}"></script><script data-goatcounter="https://rixpicks.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script><script>window.rpGcEvent=function(p,flag){{var pend=window.__rpGcPend=window.__rpGcPend||{{}};if(pend[p])return;pend[p]=1;var n=0;var go=function(){{try{{if(flag&&localStorage.getItem(flag)){{pend[p]=0;return;}}if(window.goatcounter&&goatcounter.count){{goatcounter.count({{path:p,event:true}});if(flag){{try{{localStorage.setItem(flag,'1');}}catch(e){{}}}}pend[p]=0;}}else if(n++<20)setTimeout(go,1500);else pend[p]=0;}}catch(e){{pend[p]=0;if(n++<20)setTimeout(go,3000);}}}};go();}};</script></div>{_V2_SCRIPTS}</body></html>'''

def _pt_label(iso):
    try:
        import datetime as _dt
        from zoneinfo import ZoneInfo
        d=_dt.datetime.fromisoformat(iso.replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles'))
        return d.strftime('%-I:%M %p PT')
    except Exception: return ''

# Carded-event route map (owner 11:13 regression): eid -> built-out game page. Emitted every
# build from the same manifest the pages are built from, so map and pages can never drift.
_GAME_ROUTES={}

def build_game_pages(man, css, build_sha):
    # record-integrity kill (main 10:42): a game page's lock comes from ITS OWN manifest's
    # original card_ts. Module ENTRY_LOCK resolves from the BUILDING day's manifest - on an
    # empty-day rebuild it falls through to manifest.updated and restamps yesterday's settled
    # picks with today's timestamp, implying after-the-fact bets. Never again.
    _gcts=[pp.get('card_ts') for pp in man.get('picks',[]) if pp.get('card_ts')]
    _glock=None
    if _gcts:
        _gc0=min(_gcts)
        from zoneinfo import ZoneInfo as _ZIg
        _glock=_dtc.datetime.fromisoformat(_gc0.replace('Z','+00:00')).astimezone(_ZIg('America/Los_Angeles')).strftime('%b %d').replace(' 0',' ')+', '+_pt_time(_gc0)
    # posted_at likewise comes from ITS OWN manifest: after the day rolls to an empty card these pages
    # rebuild from the last card's snapshot, whose posted_at says which of its games began first;
    # the building card's posted_at never stamps another card's picks
    _gposted=str(man.get('posted_at') or '')
    _gposted_lbl=_iso_lock_label(_gposted) if _gposted else ''
    # the building card's own game pages wear exactly the index stamp (same function, same inputs);
    # a page rebuilt from an earlier card's snapshot reads that card's posted_at and card_ts
    _same_card=man is globals().get('man')
    def _game_stamp(p):
        if _same_card: return _stamp_html(p)
        # a pick with its own card_ts is stamped from it alone (after start, or locked at card_ts)
        if _own_card_ts(p) or _ODDS_CHECKED or _posted_after_start(p,_gposted) or not (p.get('locked') or _gposted_lbl or _glock or _LOCK_KNOWN): return _stamp_html(p,_gposted)  # same honesty rules as the index stamp
        # no card_ts: its card's posted_at, before the card's earliest card_ts (another pick's lock)
        return html.escape((p.get('locked') or _gposted_lbl or _glock or ENTRY_LOCK).split(', ')[-1].replace(' PT',''))+' &middot; locked'
    "Per-game live-market pages (user, Sep 25 12:11 PM)."
    tmpl=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'game_page_template.html')).read()
    pages={}
    NAME2KEY={'espnbet':'TSB','draftkings':'DK','thescore':'TSB','hardrockbet':'HR'}  # FD sportsbook removed site-wide (his standing spec, scope settled 8:37 PM via main): game-page market rows read this map - FD here silently reintroduced FD rows on every rebuild (caught by lane-2 acceptance game-5 zero-FD)  # legacy 'espnbet' key = theScore data (U-GEO-003); _rsseen below guarantees one row per ARM
    RP_CONSTS=('const RP_FD='+json.dumps(RP_FD)+';const RP_DK='+json.dumps(RP_DK)+';\n'
        'const RP_L={FD:RP_FD,DK:RP_DK,MGM:'+json.dumps(RP_MGM)+',B365:'+json.dumps(RP_B365)+',FAN:'+json.dumps(RP_FAN)+',TSB:'+json.dumps(RP_TSB)+',HR:'+json.dumps(RP_HR)+',BR:'+json.dumps(RP_BR)+'};const RP_LEGAL_STATE='+json.dumps(TABLE,sort_keys=True)+';const RP_LEGAL_BI='+json.dumps(RP_LEGAL_BI_DATA,sort_keys=True)+';const RP_PM_DEFAULT=[\'KAL\',\'POLY\',\'DKP\',\'FDP\'];')
    STATE_OPTS=''.join('<option value="%s">%s</option>'%(c,n) for c,n in RP_STATES)
    def rt(short,url,tmpl_flag):
        # Sep 26: href never carries a raw {state} (context menu/no-JS 404s) - base domain href,
        # template lives in data-sb, rpGo substitutes the verified state at tap time.
        t=' data-template="1"' if tmpl_flag else ''
        href=('https://www.'+BKDOM[short]) if tmpl_flag else url
        return 'data-book="%s" data-sb="%s"%s onclick="return rpRoute(event,this)" href="%s" target="_blank" rel="noreferrer"'%(short,html.escape(url),t,html.escape(href))
    def rtc(short,url,lbl,style=''):
        # verified market-level link or priced inert span (J-112) - a bare homepage is never an actionable price
        generic=re.match(r'^https://www\.[a-z0-9.-]+/?$',url or '') is not None
        if generic:
            return '<span class="rpnontap" data-book="'+short+'"'+(' style="%s"'%style if style else '')+'>'+lbl+'</span>'
        return '<a '+rt(short,url,'{state}' in url)+(' style="%s"'%style if style else '')+'>'+lbl+'</a>'
    for p in man.get('picks',[]):
        g=p.get('game') or {}
        if not g: continue
        away,home=g.get('away',''),g.get('home','')
        side=p.get('side','away')
        carded_team=g.get(side,'')
        _uw=_is_underway(g)
        _kx=_kal_explicit(p.get('kalshi'))  # explicit market + side: rows name that market and price its side
        # an explicit-side pick reads its other books' pins (Polymarket) under the key chips() writes them (_ship_key:
        # a total or prop adds its class and line), never the game-key pin of a moneyline on the same game; every
        # other pick keeps the game key (for a moneyline the two keys are equal)
        _sk=_ship_key(p) if _kx else f"{away}|{home}|{(g.get('commence') or '')[:10]}"
        _shk=(SHIPPED.get(_sk) or {}) if _uw else {}
        # the Kalshi pin of an explicit-side pick sits under its own market + side (_kal_pin_key, the slot chips()
        # writes); without a side it is the game-key pin above
        _kpin=(((SHIPPED.get(_kal_pin_key(p,_kx)) or {}) if _uw else {}).get('Kalshi') if _kx else _shk.get('Kalshi'))
        _gph='last_pre_game' if _uw else 'pre_game'
        _fqt=_pt_label(((_kpin or _shk.get('Polymarket') or {}).get('ts')) or '') if _uw else ''
        _mkthdr=('Frozen pre-game prices%s - both sides' % (' - '+_fqt if _fqt else '')) if _uw else 'Live markets - both sides'
        _foot=('Prices shown are frozen pre-game references%s - in-play markets move without us. Tap a price to open the live market.' % (' as of '+_fqt if _fqt else '')) if _uw else 'Prices update live: Kalshi ticks every 60s; Polymarket & sportsbook prices refresh with each page rebuild. Tap a price to open the market.'
        _PM=[]
        _COLL[0]=_PM  # chips() below must index into THIS page's record list
        def _pmk(src,ev='',mkt='',side_='',ml=None,cents=None,link='',lv='verified',st='ok'):
            _PM.append({'src':src,'ev':ev,'mkt':mkt,'side':side_,'ml':ml,'c':cents,'link':link,'ph':_gph,'ts':'','lv':lv,'st':st})
            return ' data-mr="%d"'%(len(_PM)-1)
        rows_html=[]
        books_present=[]
        hrow={'away':away,'home':home}
        pr=sel_books(pre.get((away,home)), g) or {}
        _rsseen=set()
        for key,short in NAME2KEY.items():
            if short in _rsseen: continue  # one row per arm: a feed carrying both legacy and current keys never doubles
            rec=pr.get(key) or {}
            aml,hml=rec.get('away_ml'),rec.get('home_ml')
            if aml is None and hml is None: continue
            _rsseen.add(short)
            alink=rec.get('away_link') or rec.get('event') or ('https://www.'+BKDOM[short])
            hlink=rec.get('home_link') or rec.get('event') or ('https://www.'+BKDOM[short])
            a_lbl=('%+d'%aml) if aml is not None else '-'
            h_lbl=('%+d'%hml) if hml is not None else '-'
            if short=='FD':
                # generic Predicts homepage never substantiates a displayed selection (complaint-lens via main 9/26) - exact market url only
                _fdpu=(p.get('fdp') or {}).get('url')
                _rowpm=(' data-pm="'+html.escape(_fdpu)+'"') if _fdpu else ''
            elif short=='DK' and (p.get('dkp') or {}).get('url'):
                _rowpm=' data-pm="'+html.escape(p['dkp']['url'])+'"'
            else:
                _rowpm=''
            # Sep 26 swamp ruling: a side without its own selection link must not carry the shared
            # event url under a side-specific price - inert price, single 'view game' route per row.
            _aevt=not rec.get('away_link'); _hevt=not rec.get('home_link')
            if _aevt or _hevt:
                _evl=rec.get('event') or ''
                if not _evl:
                    _fn={s2:n2 for n2,s2 in BOOKS}.get(short,short)
                    _se=SHIPPED.get(f"{away}|{home}|{(g.get('commence') or '')[:10]}",{}).get(_fn)
                    if _se and not _stale_carryover(_fn,_se.get('link'),g): _evl=_se.get('link') or ''
                _evl=_evl or alink
                rows_html.append('<div class="mrow" data-book="'+short+'"'+_rowpm+'>'+bkimg(short)+'<span class="bk">'+short+'</span>'
                    '<span class="side">'+html.escape(away)+' <span class="pr">'+a_lbl+'</span></span>'
                    '<span class="side" style="text-align:right">'+html.escape(home)+' <span class="pr">'+h_lbl+'</span></span>'
                    +rtc(short,_evl,'view game')+'</div>')
                hrow[short.lower()+'_a']=aml; hrow[short.lower()+'_h']=hml
                books_present.append(short)
                continue
            rows_html.append('<div class="mrow" data-book="'+short+'"'+_rowpm+'>'+bkimg(short)+'<span class="bk">'+short+'</span>'
                '<span class="side">'+rtc(short,alink,html.escape(away))+'</span><span class="pr">'+rtc(short,alink,a_lbl)+'</span>'
                '<span class="side" style="text-align:right">'+rtc(short,hlink,html.escape(home),'text-align:right')+'</span><span class="pr">'+rtc(short,hlink,h_lbl)+'</span></div>')
            hrow[short.lower()+'_a']=aml; hrow[short.lower()+'_h']=hml
            books_present.append(short)
        stt=pr.get('state_templates') or {}
        for key,short in (('betmgm','MGM'),('betrivers','BR')):
            rec=stt.get(key) or {}
            aml,hml=rec.get('away_ml'),rec.get('home_ml')
            if aml is None and hml is None: continue
            link=rec.get('event') or ''
            if not link:
                # Sep 26 hunter: the index chips hold verified exact event routes via the SHIPPED
                # ledger - the game-page row uses the SAME verified route; homepage only when no
                # event url exists at all.
                _fn='BetMGM' if key=='betmgm' else 'BetRivers'
                _se=SHIPPED.get(f"{away}|{home}|{(g.get('commence') or '')[:10]}",{}).get(_fn)
                if _se and not _stale_carryover(_fn,_se.get('link'),g): link=_se.get('link') or ''
            link=link or ('https://www.'+BKDOM[short])
            a_lbl=('%+d'%aml) if aml is not None else '-'
            h_lbl=('%+d'%hml) if hml is not None else '-'
            # Sep 26 swamp ruling: MGM/BR carry EVENT-ONLY urls - both sides tapping the same event page
            # implies outcome prefill the route can't deliver. Side prices render inert; the event route
            # becomes ONE 'view game' label per row until verified side-specific selection ids exist.
            rows_html.append('<div class="mrow" data-book="'+short+'">'+bkimg(short)+'<span class="bk">'+short+'</span>'
                '<span class="side">'+html.escape(away)+' <span class="pr">'+a_lbl+'</span></span>'
                '<span class="side" style="text-align:right">'+html.escape(home)+' <span class="pr">'+h_lbl+'</span></span>'
                +rtc(short,link,'view game')+'</div>')
            hrow[short.lower()+'_a']=aml; hrow[short.lower()+'_h']=hml
            books_present.append(short)
        # Kalshi full board (user, Sep 25 12:19 PM): both sides, live-ticked. Fallback: single-side tap row.
        kal_html=''
        _kteam=(carded_team or str(p.get('name') or '')) if _kx else carded_team  # a total/prop has no carded team
        if p.get('kalshi'):
            kurl=p['kalshi']['url']; tick=kurl.rstrip('/').split('/')[-1].upper()
            board=[]; et=tick; kvol=0.0
            if _uw:
                # in play (tester caveat on build 1790470472, Sep 26): pre-game snapshots LOCK at kickoff
                # and never refresh from in-play reads - the live-board branch below is pre-game only.
                # Snapshot source: shipped-ledger cents, then manifest ship cents; the other side is
                # honestly unpriced. No snapshot at all -> the picked side ships honestly unpriced too.
                _kc=((_kpin or {}).get('cents')) or (p.get('kalshi') or {}).get('cents')
                kal_html=('<div class="mrow" data-book="KAL">'+bkimg('KAL')+'<span class="bk">KAL</span>'
                    '<span class="side"><a '+rt('KAL',kurl,False)+'>'+html.escape(_kteam)+'</a></span>'
                    '<span class="pr"><a'+_kal_tick_attrs(_kx,tick,html.escape(p['kalshi'].get('team','')))+(f' data-cents="{round(_kc)}"' if _kc else '')+_pmk('Kalshi',*(_kal_rec(_kx) if _kx else (tick,tick,side)),cents=_kc,link=kurl,st=('ok' if _kc else 'unknown'))+' '+rt('KAL',kurl,False)+'>'+(f'KAL {c2ml(_kc)}' if _kc else 'KAL')+'</a></span>'
                    '<span class="side" style="text-align:right;color:#8a8f98">pre-game snapshot</span><span class="pr"></span></div>')
                hrow['kal_a']=_kc if side=='away' else None
                hrow['kal_h']=_kc if side=='home' else None
                books_present.append('KAL')
        if p.get('kalshi') and not kal_html and not _uw:
            kurl=p['kalshi']['url']; tick=kurl.rstrip('/').split('/')[-1].upper()
            board=[]; et=tick; kvol=0.0
            try:
                import urllib.request
                # URL may end at the event ticker or at a -SIDE market ticker: try the segment as-is, then stripped.
                for cand in (tick, tick.rsplit('-',1)[0]):
                    try:
                        req=urllib.request.Request('https://api.elections.kalshi.com/trade-api/v2/markets?event_ticker=%s&status=open&limit=50'%cand,headers={'User-Agent':'Mozilla/5.0'})
                        with urllib.request.urlopen(req,timeout=10) as r: km=json.load(r)
                        ms=[m for m in km.get('markets',[]) if str(m.get('ticker','')).startswith(cand+'-')]
                        if ms:
                            et=cand
                            for m in ms:
                                try: ya=float(m.get('yes_ask_dollars') or 0)
                                except Exception: continue
                                if not (0<ya<1): continue
                                sub=str(m.get('yes_sub_title') or m.get('title') or '')
                                suf=str(m.get('ticker','')).rsplit('-',1)[-1]
                                try: kv=float(m.get('volume_dollars') or 0)
                                except Exception: kv=0
                                kvol+=kv
                                board.append((sub,str(m.get('ticker','')),suf,int(round(ya*100))))
                            break
                    except Exception: continue
            except Exception: board=[]
            def kmatch(team):
                toks=[t for t in team.lower().split() if len(t)>2]
                for sub,tk,suf,c in board:
                    sl=sub.lower()
                    if any(t in sl for t in toks): return tk,suf,c
                return None
            am=kmatch(away); hm=kmatch(home)
            # two-market event: if one side matched, the other market is the other side (handles 'A\'s' vs 'Athletics')
            if am and not hm and len(board)==2:
                o=[b for b in board if b[1]!=am[0]]
                if o: hm=(o[0][1],o[0][2],o[0][3])
            if hm and not am and len(board)==2:
                o=[b for b in board if b[1]!=hm[0]]
                if o: am=(o[0][1],o[0][2],o[0][3])
            if _kx and not (_kx[1]=='yes' and side in ('away','home') and ((am if side=='away' else hm) or ('',))[0]==_kx[0]):
                # explicit market + side: the YES-ask board stands only when the picked side's board market
                # IS this YES market; a NO side, a total or a prop renders the exact single-side row below
                am=hm=None
            base=kurl if et==tick else kurl.rsplit('-',1)[0]
            # LOCKED-PRICE BAKE (Sep 27 7:47, tester NO-GO): the picked side's baked price is the
            # LOCKED card price from the manifest, never the live board quote pulled at build time.
            # Unpicked side may show the live quote; the card side is always the lock.
            _lk=(p.get('kalshi') or {}).get('cents')
            if _lk and am and hm:
                # a prop pick (side over/under) owns no side of this board: its lock never lands on one
                if side=='away': am=(am[0],am[1],_lk)
                elif side=='home': hm=(hm[0],hm[1],_lk)
            if am and hm:
                kal_html=('<div class="mrow" data-book="KAL">'+bkimg('KAL')+'<span class="bk">KAL</span>'
                    '<span class="side"><a '+rt('KAL',base+'-'+am[1].lower(),False)+'>'+html.escape(away)+'</a></span>'
                    '<span class="pr"><a data-prc="1" data-kalmkt="'+am[0]+'" data-cents="'+str(round(am[2]))+'"'+_pmk('Kalshi',et,am[0],'away',cents=am[2],link=kurl)+' '+rt('KAL',base+'-'+am[1].lower(),False)+'>'+c2ml(am[2])+'</a></span>'
                    '<span class="side" style="text-align:right"><a '+rt('KAL',base+'-'+hm[1].lower(),False)+'>'+html.escape(home)+'</a></span>'
                    '<span class="pr"><a data-prc="1" data-kalmkt="'+hm[0]+'" data-cents="'+str(round(hm[2]))+'"'+_pmk('Kalshi',et,hm[0],'home',cents=hm[2],link=kurl)+' '+rt('KAL',base+'-'+hm[1].lower(),False)+'>'+c2ml(hm[2])+'</a></span></div>')
                hrow['kal_a']=am[2]; hrow['kal_h']=hm[2]
            else:
                kside=html.escape(p['kalshi'].get('team',''))
                kal_html=('<div class="mrow" data-book="KAL">'+bkimg('KAL')+'<span class="bk">KAL</span>'
                    '<span class="side"><a '+rt('KAL',kurl,False)+'>'+html.escape(_kteam)+'</a></span>'
                    '<span class="pr"><a'+_kal_tick_attrs(_kx,tick,kside)+' data-cents="'+str(round(p['kalshi']['cents']))+'"'+_pmk('Kalshi',*(_kal_rec(_kx) if _kx else (tick,tick,side)),cents=p['kalshi']['cents'],link=kurl)+' '+rt('KAL',kurl,False)+'>KAL '+str(c2ml(p['kalshi']['cents']))+'</a></span>'
                    '<span class="side" style="text-align:right;color:#8a8f98">full board on Kalshi</span><span class="pr"></span></div>')
                cc=p['kalshi']['cents']
                hrow['kal_a']=cc if side=='away' else None
                hrow['kal_h']=cc if side=='home' else None
            books_present.append('KAL')
        # Polymarket full board (user, Sep 25 12:19 PM): both sides, live-ticked. Fallback: single-side tap row.
        poly_html=''
        if p.get('polymarket'):
            _gs=poly_event_slug(p['polymarket']['url']) or ''
            _usv=(p.get('polymarket_us') or {})
            web=(_usv.get('url') if _usv.get('verified') else '') or (_poly_us_url(_gs) if _gs else '')
            slug=poly_event_slug(p['polymarket']['url']) or ''
            sub=poly_sub(p['polymarket']['url']) or ''
            akw=away.split()[-1]; hkw=home.split()[-1]
            if _uw:
                # in play (tester caveat on build 1790470472, Sep 26): frozen pre-game snapshot on the
                # picked side only - shipped-ledger cents, then manifest polycents; NEVER a live
                # in-play gamma read. No snapshot -> both sides honestly unpriced.
                _pf=((_shk.get('Polymarket') or {}).get('cents')) or p.get('polycents')
                ca=(_pf if side=='away' else None)
                chv=(_pf if side=='home' else None)
            else:
                ca=(poly_price(p['polymarket']['url'],akw) if _POLY_US_PRICED else None); chv=(poly_price(p['polymarket']['url'],hkw) if _POLY_US_PRICED else None)  # P1
            pvol=0.0  # gateway.polymarket.us events carry NO volume field - pvol stays 0 on authed
            # reads (reported to main Sep 27); the legacy gamma volume probe is retired with the public feed.

            if ca or chv:
                la=c2ml(ca) if ca else 'POLY'  # board price cells are price-only (390px fit); bare book name when the side was never priced
                lh=c2ml(chv) if chv else 'POLY'
                pa='data-book="POLY" data-sb="'+html.escape(web)+'" data-app="'+html.escape(web)+'" onclick="return rpRoute(event,this)" href="'+html.escape(web)+'" target="_blank" rel="noreferrer"'
                poly_html=('<div class="mrow" data-book="POLY">'+bkimg('POLY')+'<span class="bk">POLY</span>'
                    '<span class="side"><a '+pa+'>'+html.escape(away)+'</a></span>'
                    '<span class="pr"><a data-prc="1" data-polyslug="'+html.escape(slug)+'" data-polysub="'+html.escape(sub)+'" data-polykw="'+html.escape(akw)+'"'+(' data-cents="'+str(round(ca))+'"' if ca else '')+(_pmk('Polymarket',slug,sub or slug,'away',cents=ca,link=web,st=('ok' if ca else 'unknown')))+' '+pa+'>'+la+'</a></span>'
                    '<span class="side" style="text-align:right"><a '+pa+'>'+html.escape(home)+'</a></span>'
                    '<span class="pr"><a data-prc="1" data-polyslug="'+html.escape(slug)+'" data-polysub="'+html.escape(sub)+'" data-polykw="'+html.escape(hkw)+'"'+(' data-cents="'+str(round(chv))+'"' if chv else '')+(_pmk('Polymarket',slug,sub or slug,'home',cents=chv,link=web,st=('ok' if chv else 'unknown')))+' '+pa+'>'+lh+'</a></span></div>')
                hrow['poly_a']=ca; hrow['poly_h']=chv
            else:
                kw=p['name'].split()[0]
                cents=None if (_uw or not _POLY_US_PRICED) else poly_price(p['polymarket']['url'],kw)  # P1
                if _usv.get('verified') and _usv.get('cents'): cents=_usv['cents']  # 9/27: .us pick-side mid wins
                lbl=('POLY '+str(c2ml(cents))) if cents else 'POLY'
                poly_html=('<div class="mrow" data-book="POLY">'+bkimg('POLY')+'<span class="bk">POLY</span>'
                    '<span class="side"><a data-book="POLY" data-sb="'+html.escape(web)+'" data-app="'+html.escape(web)+'" onclick="return rpRoute(event,this)" href="'+html.escape(web)+'" target="_blank" rel="noreferrer">'+html.escape(carded_team)+'</a></span>'
                    '<span class="pr"><a data-polyslug="'+html.escape(slug)+'" data-polysub="'+html.escape(sub)+'" data-polykw="'+html.escape(kw)+'"'+_pmk('Polymarket',slug,sub or slug,side,cents=cents,link=web,st=('ok' if cents else 'unknown'))+' data-book="POLY" data-sb="'+html.escape(web)+'" data-app="'+html.escape(web)+'" onclick="return rpRoute(event,this)" href="'+html.escape(web)+'" target="_blank" rel="noreferrer">'+lbl+'</a></span>'
                    '<span class="side" style="text-align:right;color:#8a8f98">full board on Polymarket</span><span class="pr"></span></div>')
                hrow['poly_a']=cents if side=='away' else None
                hrow['poly_h']=cents if side=='home' else None
            if not _POLY_US_PRICED: poly_html=re.sub(r' data-poly(slug|sub|kw)="[^"]*"','',poly_html)  # P1: kill client tick on .us-linked rows
            books_present.append('POLY')
        # Per-book price-history charts (user, Sep 25 12:20 PM): Kalshi-style line, one per platform.
        lg=p.get('espn_league','')
        ma=_meta_for(lg,away); mh=_meta_for(lg,home)
        abbr_a=ma.get('abbr') or away.split()[-1][:4].upper(); abbr_h=mh.get('abbr') or home.split()[-1][:4].upper()
        def tlogo(mm):
            u=mm.get('logo','')
            return '<img src="%s" alt="" style="width:54px;height:54px;object-fit:contain" onerror="this.remove()">'%html.escape(u) if u else ''
        matchup=('<div style="display:flex;align-items:center;justify-content:space-between;margin:16px 0 4px;text-align:center">'
            '<a href="team-%s.html" style="flex:1;text-decoration:none;color:inherit">%s<div style="font-weight:700;margin-top:4px">%s</div></a>'
            '<div style="flex:1.6"><div style="font-size:18px;font-weight:800">%s vs %s</div>'
            '<div class="sub" style="margin-top:3px">%s</div></div>'
            '<a href="team-%s.html" style="flex:1;text-decoration:none;color:inherit">%s<div style="font-weight:700;margin-top:4px">%s</div></a></div>'
            )%(team_slug(away),tlogo(ma),html.escape(abbr_a),
               html.escape(away.split()[-1] if len(away.split())>1 else away),html.escape(home.split()[-1] if len(home.split())>1 else home),
               html.escape(_pt_label(g.get('commence',''))),
               team_slug(home),tlogo(mh),html.escape(abbr_h))
        teamlinks=''
        charts_html=''
        # price-history graphs removed (user 9/26 10:58 iMessage via main) - no chart markup emitted
        HIST[(away,home)]=hrow
        ch=_chips_fn(p)
        espn=html.escape(p.get('espn_league',''))
        mkt=_pick_mclass(p)
        _gln=_pick_line(p)
        _glnattr=(' data-line="%g"'%_gln) if (_gln is not None and mkt in ('spread','total')) else ''  # game-page verdict input (rpGameGrade)
        when=(_pt_date(g.get('commence','')) or 'Date unavailable')+' · '+_pt_label(g.get('commence',''))
        if g.get('eid') and _pt_date(g.get('commence',''))<_dtc.datetime.now(__import__('zoneinfo').ZoneInfo('America/Los_Angeles')).date().isoformat():
            try:
                _sj=_espn_get('https://site.api.espn.com/apis/site/v2/sports/%s/summary?event=%s'%(p.get('espn_league',''),str(g['eid'])))
                _cc=((_sj.get('header') or {}).get('competitions') or [{}])[0]
                _state=((_cc.get('status') or {}).get('type') or {})
                if str(_cc.get('id'))==str(g['eid']) and _state.get('state')=='post':
                    _scores={c.get('homeAway'):c.get('score') for c in (_cc.get('competitors') or [])}
                    if _scores.get('away') is not None and _scores.get('home') is not None:
                        when='Final · '+html.escape(away)+' '+str(_scores['away'])+' - '+html.escape(home)+' '+str(_scores['home'])+' · '+when
                    else: when='Final · '+when
            except Exception: pass
        inst=game_instance(g)
        inst_lbl=(' ('+inst+')') if inst else ''
        if not _uw:
            _kal_rows='KAL' in books_present
            _pm_rows='POLY' in books_present
            _sb_rows=any(b not in ('KAL','POLY') for b in books_present)
            _bits=[]
            # C-3: Kalshi rows carry the build's price (no client tick), refreshed with each page rebuild
            if _kal_rows and _pm_rows: _bits.append('Kalshi and Polymarket refresh each rebuild')
            elif _kal_rows: _bits.append('Kalshi refreshes each rebuild')
            elif _pm_rows: _bits.append('Polymarket refreshes each rebuild')
            if _sb_rows: _bits.append('sportsbook rows refresh with each page rebuild')
            _foot=('Prices update live: '+'; '.join(_bits)+'. Tap a price to open the market.') if _bits else 'No live market rows on this page yet - tap a pick chip to open the market.'
        page_html=tmpl
        for tok,val in [('__TITLE__',html.escape(away+' at '+home)),('__CSS__',css),('__NUM__',str(p['num'])),
            ('__INST__',inst_lbl),('__ESPN__',espn),('__AWAY__',html.escape(away)),('__HOME__',html.escape(home)),('__GPK__',_gpk_for(away,home,g.get('commence',''))[0]),('__AAB__',abbr_a),('__HAB__',abbr_h),  # swamp 9/26: gpk registry blanks on unregistered games rendered UNLABELED arbiter-only scores - abbrs come from the same verified _meta_for source as the matchup display
            ('__EID__',html.escape(str(g.get('eid') or ''))),('__CEID__',html.escape(str(g.get('ceid') or ''))),('__COMP__',html.escape(str(g.get('comp') or ''))),('__COUNTED__',' data-counted="1"' if p.get('result') in ('WIN','LOSS','PUSH') else ''),
            ('__SIDE__',side),('__MKT__',mkt),('__LINEATTR__',_glnattr),('__NAME__',html.escape(p['name'])),('__UNITS__',_ladder_words(p)),
            ('__ODDS__',html.escape(p['odds'])),('__LOCK__',_game_stamp(p)),('__SUB__',html.escape(p.get('sub',''))),('__WHEN__',html.escape(when)),
            ('__MKTHDR__',_mkthdr),('__FOOTNOTE__',_foot),
            ('__CHIPS__',ch),('__MATCHUP__',matchup),('__TEAMLINKS__',teamlinks),('__ROWS__',''.join(rows_html)),('__KAL__',kal_html),('__POLY__',poly_html),('__ROOM__','g%s-%s'%(p['num'],(_pt_date(g.get('commence','')) or 'card'))),('__START__',g.get('commence','') or ''),
            ('__CHARTS__',charts_html),('__BUILD__',build_sha),('__RPARB__',ARB_INJECT),('__RPCONSTS__',RP_CONSTS+'\nlet RP_MARKETS='+json.dumps(_PM,separators=(',',':'))+';'),('__STATEOPTS__',STATE_OPTS),('__STATECODES__','['+','.join(chr(34)+c+chr(34) for c,_ in RP_STATES)+']')]:
            page_html=page_html.replace(tok,val)
        pages['game-%s.html'%p['num']]=page_html
        _eid_rt=str(g.get('eid') or '')
        if _eid_rt.isdecimal():
            _prev_rt=_GAME_ROUTES.get(_eid_rt)
            if not _prev_rt or int(str(p['num']))<int(_prev_rt.split('-')[1].split('.')[0]):
                _GAME_ROUTES[_eid_rt]='game-%s.html'%p['num']
        _comp_rt=str(g.get('comp') or '')
        if _comp_rt.isdecimal():
            _prev_rt=_GAME_ROUTES.get(_comp_rt)
            if not _prev_rt or int(str(p['num']))<int(_prev_rt.split('-')[1].split('.')[0]):
                _GAME_ROUTES[_comp_rt]='game-%s.html'%p['num']
        _COLL[0]=_MARKETS  # restore the index collector for the next build phase
    return pages

# game-N.html is reused by every card, so a number this build does not rebuild (the card has
# fewer picks, or the empty-card hold found no exact snapshot) kept serving an older card's game
# as if current, and backfill_history.py kept refreshing its hist-N.json from that old market.
# Such a page becomes a fixed notice: the URL keeps resolving, and it carries no event id and no
# market, so nothing keeps pulling history for it (data-retired marks it for backfill_history.py).
# hist-*.json is left alone here: record-final stages only the pages it rebuilds, and an extra
# modified file would trip its unstaged-output check. The notice is byte-stable across rebuilds.
_RETIRED_GAME_TMPL='''<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>Past game - &rsquo;RixPicks</title>
<style>__CSS__</style>
<link rel="icon" href="favicon.ico" sizes="any"><link rel="icon" type="image/png" sizes="32x32" href="favicon-32.png"><link rel="apple-touch-icon" href="apple-touch-icon.png">
</head><body>
<div class="wrap">
<a class="back" href="./">&larr; Today&rsquo;s picks</a>
<div class="sect" style="margin-top:18px">Past game</div>
<div class="pick" data-retired="1"><div class="sub">This game page belonged to an earlier card and is no longer updated. Every graded pick and its final result is on the record.</div></div>
<div class="foot"><a href="record.html">Full record</a> &middot; <a href="./">Today&rsquo;s picks</a></div>
</div>
</body></html>'''

def _retire_game_pages(out_dir, keep, css):
    stub=scrub_shipped(_RETIRED_GAME_TMPL.replace('__CSS__',css))
    retired=[]
    for path in sorted(__import__('glob').glob(os.path.join(out_dir,'game-*.html'))):
        fn=os.path.basename(path)
        m=re.match(r'game-([0-9]+)\.html$',fn)
        if not m or fn in keep: continue
        try: cur=open(path).read()
        except Exception: cur=None
        if cur!=stub: open(path,'w').write(stub)
        retired.append(fn)
    return retired


def team_slug(name):
    return re.sub(r'[^a-z0-9]+','-',name.lower()).strip('-')

def _team_from_listing(listing,name):
    # Cards name college and MLS sides by short forms ('UCLA', 'Penn State', 'Atlanta United')
    # that never equal ESPN's displayName ('UCLA Bruins', 'Atlanta United FC'), which left those
    # team pages blank. Exact displayName wins; otherwise exactly ONE team must carry the name as
    # its short name, location, nickname or abbreviation, or as its displayName without a
    # trailing FC/SC/CF. An ambiguous name resolves to no team rather than a guessed one.
    want=(name or '').casefold().strip()
    if not want: return None
    rows=[(r.get('team') or {}) for r in ((((listing or {}).get('sports') or [{}])[0].get('leagues') or [{}])[0].get('teams') or [])]
    for t in rows:
        if (t.get('displayName') or '').casefold().strip()==want: return t
    def _club(s): return re.sub(r'\s+(fc|sc|cf)$','',(s or '').casefold().strip())
    hits={}
    for t in rows:
        forms={(t.get(k) or '').casefold().strip() for k in ('shortDisplayName','location','nickname','abbreviation')}
        if want in forms or (_club(t.get('displayName')) and _club(t.get('displayName'))==_club(want)):
            hits[str(t.get('id'))]=t
    return next(iter(hits.values())) if len(hits)==1 else None

def build_team_pages(man, css, build_sha):
    "Per-team stat pages, tappable from game pages (user, Sep 25 12:23 PM)."
    tmpl=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'team_page_template.html')).read()
    pages={}
    teams=set()
    # Preserve the existing evergreen team-page family when today's card is empty.
    # Identity comes from the page's own structured data, never from its stale date/score.
    _oldmeta={}  # never-degrade rail (main 10:43): last served record/logo per team
    for old in __import__('glob').glob(os.path.join(os.path.dirname(out) or '.','team-*.html')):
        try:
            text=open(old).read()
            match=re.search(r'<div class="pick" data-espn="([^"]+)" data-team="([^"]+)"',text)
            if match:
                _k=(html.unescape(match.group(1)),html.unescape(match.group(2)))
                teams.add(_k)
                _om={}
                _rm=re.search(r'Record ([0-9]+-[0-9]+(?:-[0-9]+)?)',text)
                if _rm: _om['rec']=_rm.group(1)
                _lm=re.search(r'<img src="(https?://[^"]+)"[^>]*width:26px',text)
                if _lm: _om['logo']=html.unescape(_lm.group(1))
                if _om: _oldmeta[_k]=_om
        except Exception: pass
    for p in man.get('picks',[]):
        g=p.get('game') or {}
        if not g: continue
        teams.add((p.get('espn_league',''),g.get('away','')))
        teams.add((p.get('espn_league',''),g.get('home','')))
    info=dict(TEAM_META)
    _team_listing={}
    # Historical cards are part of the site even when current manifest is empty.
    # Retain their team identities across clean builds, not only in workspaces with old HTML.
    try:
        import glob as _team_glob
        for snap in _team_glob.glob('manifests/manifest-*.json'):
            for old_pick in (json.load(open(snap)).get('picks') or []):
                game=old_pick.get('game') or {}; league=old_pick.get('espn_league') or ''
                if league:
                    for side in ('away','home'):
                        if game.get(side): teams.add((league,game[side]))
    except Exception as _te:
        print('TEAM HISTORY DISCOVERY FAILED: '+str(_te),file=sys.stderr)
    for lg,name in sorted(teams):
        if not name: continue
        meta=info.get((lg,name)) or {}
        tid=meta.get('id'); abbr=meta.get('abbr',''); logo=meta.get('logo',''); rec=meta.get('record','')
        if not tid and lg:
            try:
                # limit: ESPN's listing stops at 50 teams by default (college football has 700+)
                if lg not in _team_listing: _team_listing[lg]=_espn_get('https://site.api.espn.com/apis/site/v2/sports/%s/teams?limit=1000'%lg)
                candidate=_team_from_listing(_team_listing[lg],name)
                if candidate:
                    tid=candidate.get('id'); abbr=candidate.get('abbreviation',''); logo=candidate.get('logo',''); rec=''
            except Exception: pass
        if tid and lg and (not rec or not logo):
            # meta-fill class kill (main 10:43): TEAM_META is empty on no-card days and the teams
            # listing carries no record - pull record/logo from the ESPN team endpoint instead of
            # shipping an empty header. A failed fetch falls through to the last served values.
            try:
                _tj=_espn_get('https://site.api.espn.com/apis/site/v2/sports/%s/teams/%s'%(lg,tid))
                _tt=_tj.get('team') or {}
                if not logo:
                    _tl=_tt.get('logos') or []
                    if _tl and _tl[0].get('href'): logo=_tl[0]['href']
                if not rec:
                    for _ri in ((_tt.get('record') or {}).get('items') or []):
                        if _ri.get('summary') and (_ri.get('type')=='total' or not rec): rec=_ri['summary']
                        if _ri.get('type')=='total' and rec: break
            except Exception: pass
        _pv=_oldmeta.get((lg,name)) or {}
        if not rec: rec=_pv.get('rec','')
        if not logo: logo=_pv.get('logo','')
        logo_html='<img src="%s" alt="" style="width:26px;height:26px;object-fit:contain;margin-right:8px" onerror="this.remove()">'%html.escape(logo) if logo else ''
        last5=[]; upcoming=[]; _scored=[]; streak=''
        import datetime as _dtn
        from zoneinfo import ZoneInfo as _ZI
        if tid and lg:
            try:
                sch=_espn_get('https://site.api.espn.com/apis/site/v2/sports/%s/teams/%s/schedule'%(lg,tid))
                # oldest first: ESPN serves soccer schedules newest-first, and the [-5:]/[-10:]
                # slices and the streak below read the END of this list as the latest games
                for ev in sorted(sch.get('events',[]),key=lambda e:str(e.get('date') or '')):
                    comp=(ev.get('competitions') or [{}])[0]
                    st=(comp.get('status') or {}).get('type') or {}
                    comps=comp.get('competitors',[])
                    me=next((c for c in comps if str((c.get('team') or {}).get('id'))==str(tid)),{})
                    opp=next((c for c in comps if str((c.get('team') or {}).get('id'))!=str(tid)),{})
                    opp_nm=((opp.get('team') or {}).get('abbreviation')) or ((opp.get('team') or {}).get('displayName',''))
                    loc='vs' if me.get('homeAway')=='home' else '@'
                    dt=_pt_date(str(ev.get('date','')))
                    if st.get('completed'):
                        def _sc(c):
                            v=c.get('score',0)
                            if isinstance(v,dict): v=v.get('value',0)
                            try: return int(float(v))
                            except Exception: return None
                        ms=_sc(me); os_=_sc(opp)
                        if ms is None or os_ is None: continue
                        wl='W' if ms>os_ else ('L' if ms<os_ else 'T')
                        last5.append('%s %d-%d %s %s · %s'%(wl,ms,os_,loc,opp_nm,dt[5:]))
                        _scored.append((ms,os_))
                    else:
                        if dt and dt >= _dtn.datetime.now(_ZI('America/Los_Angeles')).date().isoformat() and len(upcoming)<3: upcoming.append('%s %s · %s'%(loc,opp_nm,dt[5:]))
                last5=last5[-5:]
                if last5:
                    streak=last5[-1][0]
                    k=1
                    for r in reversed(last5[:-1]):
                        if r[0]==streak: k+=1
                        else: break
                    streak=streak+str(k)
            except Exception: pass
        # ESPN schedule empty (or postseason-thin) for MLB -> Stats API fallback.
        # K16 (Sep 29 audit): postseason ESPN yields only the completed playoff game(s);
        # merging regular-season finals from statsapi keeps Last 5/Last 10 truthful.
        _fb_next=None
        if lg=='baseball/mlb' and tid and len(_scored)<5:
            try:
                import datetime as _dml
                from zoneinfo import ZoneInfo as _Zml
                _fb=mlb_form_fallback(tid,_espn_get,_dml.datetime.now(_Zml('America/Los_Angeles')).date().isoformat())
                if _fb:
                    _merged=[]; _seen=set()
                    for r,s in zip(_fb['last5'],_fb['scored']):
                        _k=r.rsplit(' · ',1)[-1]+'|'+' '.join(r.split()[:3])
                        if _k not in _seen: _seen.add(_k); _merged.append((r,s))
                    for r,s in zip(last5,_scored):
                        _k=r.rsplit(' · ',1)[-1]+'|'+' '.join(r.split()[:3])
                        if _k not in _seen: _seen.add(_k); _merged.append((r,s))
                    last5=[r for r,_ in _merged][-5:]; _scored=[s for _,s in _merged]
                    if last5:
                        streak=last5[-1][0]; k=1
                        for r in reversed(last5[:-1]):
                            if r[0]==streak: k+=1
                            else: break
                        streak=streak+str(k)
                    if not upcoming: upcoming=_fb['upcoming']
                    _fb_next=_fb['next']
            except Exception: pass
        # None = the source gave no answer (error, no team id, or the bare {} the site API returns):
        # the page says the data is unavailable. Only a list the source actually returned, empty,
        # may read 'None reported.'
        injuries=None
        if tid and lg:
            try:
                inj=_espn_get('https://site.api.espn.com/apis/site/v2/sports/%s/teams/%s/injuries'%(lg,tid))
                _lists=[v for v in (inj.get('items'),inj.get('injuries')) if isinstance(v,list)]
                if _lists:
                    items=next((v for v in _lists if v),[])
                    if items and isinstance(items[0],dict) and 'injuries' in items[0]:
                        flat=[]
                        for it in items: flat+=it.get('injuries') or []
                        items=flat
                    _inj=[]
                    for it in items[:6]:
                        ath=(it.get('athlete') or {}).get('displayName','?')
                        stat=str(it.get('status') or '')
                        det=str(it.get('type') or it.get('description') or '')[:60]
                        _inj.append('%s · %s%s'%(ath,stat,(' - '+det) if det else ''))
                    injuries=_inj
            except Exception: injuries=None
        form_html=''.join('<div class="sub" style="padding:7px 0;border-bottom:1px solid rgba(127,127,127,.15)">%s</div>'%html.escape(r) for r in reversed(last5)) or '<div class="sub">No recent games found.</div>'
        _l10=_scored[-10:]; _n10=len(_l10)  # audit batch 7: 'last 10' section must BE last 10, not season-to-date
        avgs_html=('<div class="sub" style="padding:7px 0">Scored %.1f &middot; allowed %.1f per game over last %d</div>'%(sum(a for a,_ in _l10)/_n10,sum(b for _,b in _l10)/_n10,_n10)) if _n10 else '<div class="sub">Not enough recent games.</div>'
        next_html=''.join('<div class="sub" style="padding:7px 0;border-bottom:1px solid rgba(127,127,127,.15)">%s</div>'%html.escape(r) for r in upcoming) or '<div class="sub">No upcoming games listed.</div>'
        inj_html=(''.join('<div class="sub" style="padding:7px 0;border-bottom:1px solid rgba(127,127,127,.15)">%s</div>'%html.escape(r) for r in injuries) or '<div class="sub">None reported.</div>') if injuries is not None else '<div class="sub">Injury data unavailable.</div>'
        tagline=' · '.join(x for x in [rec and ('Record '+rec), streak and ('Streak '+streak)] if x)
        today=''; current_game=None
        import datetime as _dt_team
        from zoneinfo import ZoneInfo as _ZI_team
        _build_pt=_dt_team.datetime.now(_ZI_team('America/Los_Angeles')).date().isoformat()
        for p in man.get('picks',[]):
            g=p.get('game') or {}
            if name not in (g.get('away',''),g.get('home','')): continue
            game_day=_pt_date(g.get('commence',''))
            if not game_day or game_day<_build_pt: continue  # old card never masquerades as today's matchup
            if current_game is None or g['commence']<current_game['commence']: current_game=g
        # An empty/currently unrelated card still gets the team's next actual scheduled event.
        if not current_game and tid and lg:
            try:
                for ev in sch.get('events',[]):
                    comp=(ev.get('competitions') or [{}])[0]
                    ev_date=ev.get('date') or comp.get('date') or ''
                    ev_day=_pt_date(ev_date)
                    if not ev_day or ev_day<_build_pt: continue
                    if ((comp.get('status') or {}).get('type') or {}).get('completed'): continue
                    me=next((c for c in comp.get('competitors',[]) if str((c.get('team') or {}).get('id'))==str(tid)),None)
                    opp=next((c for c in comp.get('competitors',[]) if str((c.get('team') or {}).get('id'))!=str(tid)),None)
                    if not me or not opp: continue
                    other=(opp.get('team') or {}).get('displayName') or (opp.get('team') or {}).get('abbreviation')
                    if not other: continue
                    g={'commence':ev_date,'eid':ev.get('id'),'away':name if me.get('homeAway')=='away' else other,'home':name if me.get('homeAway')=='home' else other}
                    if current_game is None or ev_date<current_game['commence']: current_game=g
            except Exception: pass
        if not current_game and _fb_next: current_game=_fb_next  # MLB Stats API fallback next event
        if current_game:
            g=current_game; opp=g.get('home') if g.get('away')==name else g.get('away')
            label='Today' if _pt_date(g.get('commence',''))==_build_pt else 'Next up'
            when=_pt_label(g.get('commence','')) if label=='Today' else _dt_team.datetime.fromisoformat(g['commence'].replace('Z','+00:00')).astimezone(_ZI_team('America/Los_Angeles')).strftime('%a, %b %-d, %-I:%M %p PT')
            today='%s: %s %s · %s'%(label,('vs' if g.get('home')==name else '@'),opp,when)
        page=tmpl
        for tok,val in [('__TEAM__',html.escape(name)),('__CSS__',css),('__RECORD__',html.escape(rec)),
            ('__TAGLINE__',html.escape(tagline)),('__TODAY__',html.escape(today)),('__LOGO__',logo_html),
            ('__LIVE__',''),('__FORM__',form_html),('__AVGS__',avgs_html),('__NEXT__',next_html),
            ('__INJURIES__',inj_html),('__BUILD__',build_sha)]:
            page=page.replace(tok,val)
        page=page.replace('<div class="pick">','<div class="pick" data-espn="%s" data-team="%s" data-abbr="%s" data-eid="%s" data-game-day="%s">'%(html.escape(lg),html.escape(name),html.escape(abbr),html.escape(str(current_game.get('eid') or '') if current_game else ''),html.escape(_pt_date(current_game.get('commence','')) if current_game else '')),1)
        pages['team-%s.html'%team_slug(name)]=page
    return pages

import os
import time
build_sha=str(int(time.time()))
page=page.replace('{build_sha}',build_sha)
os.makedirs(os.path.dirname(out) or '.',exist_ok=True)
# index_nocanon.html is retired (Oct 2): it was an orphaned second copy of the homepage, served
# publicly and read by nothing. A build aimed at that path writes this fixed notice instead -
# noindex, the homepage as canonical, an instant hop there - so no twin run can bring the
# duplicate back. Byte-stable across builds; every other output of the run is unchanged.
_RETIRED_HOME='''<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<link rel="canonical" href="https://rix-picks.com/">
<meta http-equiv="refresh" content="0; url=./">
<title>&rsquo;RixPicks</title>
<style>body{margin:0;background:#000;color:#f2f5f4;font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}.wrap{max-width:560px;margin:0 auto;padding:40px 22px}a{color:#2aa88f}</style>
<link rel="icon" href="favicon.ico" sizes="any"><link rel="icon" type="image/png" sizes="32x32" href="favicon-32.png"><link rel="apple-touch-icon" href="apple-touch-icon.png">
</head><body>
<div class="wrap" data-retired="1">Today&rsquo;s picks are on the <a href="./">&rsquo;RixPicks home page</a>.</div>
</body></html>
'''
if os.path.basename(out)=='index_nocanon.html':
    open(out,'w').write(_RETIRED_HOME)
    print('retired: index_nocanon.html (duplicate homepage) - noindex notice, canonical https://rix-picks.com/')
else:
    open(out,'w').write(scrub_shipped(_site_overrides(page)))
_css=page.split('<style>')[1].split('</style>')[0]

FUTURES_TMPL='''<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>RixPicks Futures</title><meta property="og:type" content="website"><meta property="og:url" content="https://rix-picks.com/futures.html"><meta property="og:title" content="&rsquo;RixPicks Futures"><meta property="og:description" content="Free picks, live tracked, every league in one place. Built in public - the record is never edited."><meta property="og:image" content="https://rix-picks.com/og-card.png"><meta name="twitter:card" content="summary_large_image"><style>__CSS__</style><style>body{overscroll-behavior-y:none}.wrap{min-height:101vh}</style><meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
<script src="https://cdn.onesignal.com/sdks/web/v16/OneSignalSDK.page.js" defer></script>
<script>window.OneSignalDeferred=window.OneSignalDeferred||[];OneSignalDeferred.push(async function(OneSignal){try{await OneSignal.init({appId:"5e86ebe3-a135-4984-9623-db83a0f1840c",serviceWorkerPath:"OneSignalSDKWorker.js",serviceWorkerParam:{scope:(location.pathname.indexOf("/rixpicks/")===0?"/rixpicks/":"/")}  /* Sep 26: SW scope must match the ORIGIN's path root - rix-picks.com serves at /, github.io at /rixpicks/ */});try{OneSignal.Notifications.addEventListener("permissionChange",function(granted){if(granted&&!localStorage.getItem("rp_gc_push")){rpGcEvent("new-user-push","rp_gc_push");}});}catch(e){}}catch(e){}});</script>
<script>__RPARB__</script>
</head><body>
<div id="rpPull"></div>
<div class="wrap">
<h1><a href="index.html"><span class="tick">&rsquo;</span>RixPicks</a></h1>
<div class="status">Futures &middot; __COUNT__ picks &middot; prices labeled by source (Kalshi ask or Polymarket) vs carded entry</div>
<div class="intro">Entry = the price we carded. Live = current market. Arrow shows movement since entry.</div>
<div class="intro"><span id="rpFutPre">Live quotes as of </span><span id="rpFutAsOf">__FUTASOF__</span><span id="rpFutTail"> PT &middot; refresh every ~5 min</span></div>
__ROWS__
<div id="rpFd" style="display:none;position:fixed;top:0;left:0;right:0;bottom:0;z-index:70;background:rgba(0,0,0,.78);align-items:flex-end;justify-content:center" onclick="if(event.target===this)rpFdClose()"><div id="rpFdBox" style="background:#000000;border-top:1px solid rgba(255,255,255,.14);border-radius:16px 16px 0 0;width:100%;max-width:520px;max-height:78vh;overflow-y:auto;padding:16px;color:#ECECF1"></div></div>
<div class="unitmath" style="margin-top:18px">Each price is labeled with its source (Kalshi ask or Polymarket) &middot; refresh live &middot; build __BUILD__</div>
</div>
<script>
async function rpFutTick(){
 var bySlug={};
 document.querySelectorAll('.futrow[data-pslug]').forEach(function(r){
  if(!r.dataset.pslug)return;
  if(r.dataset.ksrc==='kalshi')return;  /* 9/27: Kalshi-sourced rows tick from Kalshi only */
  (bySlug[r.dataset.pslug]=bySlug[r.dataset.pslug]||[]).push(r);
 });
 var slugs=Object.keys(bySlug);
 await Promise.all(slugs.map(async function(slugS){
  try{
   var res=await fetch('https://gamma-api.polymarket.com/events?slug='+slugS+'&_='+Date.now());
   var ev=await res.json();
   if(!ev||!ev.length)return;
   var mkts=ev[0].markets||[];
   (window.__rpFutMkts=window.__rpFutMkts||{})[slugS]=mkts;
   bySlug[slugS].forEach(function(r){
    var kw=(r.dataset.pkw||'').toLowerCase();
    var m=null;
    for(var i=0;i<mkts.length;i++){if((mkts[i].question||'').toLowerCase().indexOf(kw)>=0){m=mkts[i];break;}}
    if(!m)return;
    var outs=[];try{outs=JSON.parse(m.outcomes||'[]');}catch(e){}
    var pr=[];try{pr=JSON.parse(m.outcomePrices||'[]');}catch(e){}
    var idx=0;
    for(var j=0;j<outs.length;j++){if(String(outs[j]).toLowerCase()==='yes'){idx=j;break;}}
    var p=parseFloat(pr[idx]);
    if(!(p>0&&p<1))return;window.__rpPolyOk=Date.now();(window.__rpPolyOkByFid=window.__rpPolyOkByFid||{})[r.dataset.fid]=Date.now();  /* swarm 7 HIGH: a row's liveness = ITS last valid parsed price - a response without the row's market stamps nothing */
    var c=p*100;
    var ml=c>=50?-Math.round(c/(100-c)*100):Math.round((100-c)/c*100);
    var el=r.querySelector('.futlive');
    el.textContent=(ml>0?'+':'')+ml;var _sl=r.querySelector('.futsrc');if(_sl)_sl.textContent='POLYMARKET';
    var entry=r.dataset.entry||'+0';
    var eMl=parseInt(entry.replace('+',''),10)||100;
    var eImp=eMl>0?100/(eMl+100):(-eMl)/((-eMl)+100);
    var mv=r.querySelector('.futmove');
    if(p>eImp+0.005){mv.innerHTML='<span style="color:#3ecf6f">&#9650; shortened from '+entry+' ('+(eImp*100).toFixed(1)+'% &rarr; '+c.toFixed(1)+'%)</span>';}
    else if(p<eImp-0.005){mv.innerHTML='<span style="color:#e5484d">&#9660; drifted from '+entry+' ('+(eImp*100).toFixed(1)+'% &rarr; '+c.toFixed(1)+'%)</span>';}
    else{mv.textContent='steady vs entry '+entry+' ('+(eImp*100).toFixed(1)+'%)';}
   });
  }catch(e){}
 }));
 try{var _nw=Date.now();document.querySelectorAll('.futrow').forEach(function(r){
  var polyDead=r.dataset.pslug&&(_nw-((window.__rpPolyOkByFid||{})[r.dataset.fid]||0))>30000;
  var kalDead=false;  /* 9/27: server-side futures_quotes.py owns Kalshi numbers (proxy tick removed per main) - rows re-seed each rebuild */
  var dm=!!(polyDead||kalDead);
  var lv=r.querySelector('.futlive');var mv=r.querySelector('.futmove');
  var hasKnown=!!((r.dataset.pslug&&(window.__rpPolyOkByFid||{})[r.dataset.fid])||(r.dataset.kalticker&&(window.__rpKalOkByFid||{})[r.dataset.fid]));  /* 'last known' requires a prior VERIFIED price (stamp present); a never-priced row has no last known - it is 'unavailable', never mislabeled */
  var dmK=dm&&hasKnown;
  if(lv){lv.style.opacity=dmK?'.55':'';var lk=r.querySelector('.futlk');if(dmK&&!lk){lv.insertAdjacentHTML('afterend','<span class="futlk" style="font-size:10px;color:#8a8f98;font-weight:600;letter-spacing:.04em;margin-left:6px;vertical-align:1px">last known</span>');}if(!dmK&&lk)lk.remove();}
  if(mv){mv.style.opacity=dmK?'.55':'';
   if(dm&&!mv.textContent){mv.textContent='live price unavailable - checking again shortly';}}  /* his 9/26 seamless bar: dead source = quiet dim + last confirmed data stays; 'never' is not a timestamp; no alarm copy */
  if(window.__rpFdFid&&r.dataset.fid===window.__rpFdFid&&!r.dataset.kalticker){rpFdRenderLive(r);}  /* tester regression Sep 26: the open sheet rides EVERY tick incl. failed fetches - one render point after the staleness decision; KAL-driven sheets untouched while the lane is dormant */
 });}catch(e6){}  /* honesty dims (approved Sep 26): >30s stale source dims AND labels the row's live line; stale never re-stamps or passes as live */
}
try{
 var rpFutIds2=[];
 document.querySelectorAll('.futrow').forEach(function(r){if(r.dataset.fid)rpFutIds2.push(r.dataset.fid);});
 localStorage.setItem('rp_fut_seen',JSON.stringify(rpFutIds2));
}catch(e){}
let rpPtrY=null,rpPtrPull=0,rpPtrOn=false;
document.addEventListener('touchstart',function(e){if(e.touches.length===1&&window.scrollY<2){rpPtrY=e.touches[0].clientY;rpPtrPull=0;rpPtrOn=true;}else{rpPtrOn=false;rpPtrY=null;rpPtrPull=0;}},{passive:true});
document.addEventListener('touchmove',function(e){if(!rpPtrOn||rpPtrY===null)return;const d=e.touches[0].clientY-rpPtrY;if(d>rpPtrPull)rpPtrPull=d;
 if(rpPtrPull>50){const el=document.getElementById('rpPull');if(el){el.style.transform='translateY(0)';el.textContent='release to refresh';}}},{passive:true});
function rpPtrEnd(){const el=document.getElementById('rpPull');
 if(rpPtrOn&&rpPtrPull>50){if(el){el.style.transform='translateY(0)';el.textContent='refreshing...';}
  Promise.resolve(rpFutTick()).then(function(){setTimeout(function(){if(el)el.style.transform='translateY(-100%)';},900);});}
 else if(el){el.style.transform='translateY(-100%)';}
 rpPtrOn=false;rpPtrY=null;rpPtrPull=0;}
document.addEventListener('touchend',rpPtrEnd,{passive:true});
document.addEventListener('touchcancel',rpPtrEnd,{passive:true});
rpFutTick();setInterval(rpFutTick,2000); /* approved Sep 26: POLY rides 2s (CORS *) */
const RP_BUILD='__BUILD__';
try{fetch('https://api.rix-picks.com/beacon',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({page:location.pathname,build:RP_BUILD,vw:innerWidth,vh:innerHeight,dpr:devicePixelRatio,ua:navigator.userAgent}),keepalive:true}).catch(function(){});}catch(e){}
window.addEventListener('pageshow',function(){try{
 if(sessionStorage.getItem('rp_reloaded')===RP_BUILD)return;
 fetch(location.pathname+'?cb='+Date.now(),{cache:'no-store'}).then(function(r){return r.text();}).then(function(t){
  var m=t.match(/RP_BUILD='([^']+)'/);var fresh=m?m[1]:null;
  if(fresh&&fresh!==RP_BUILD){sessionStorage.setItem('rp_reloaded',fresh);location.replace(location.pathname+'?v='+fresh);}
 }).catch(function(){});
}catch(e){}});
/* futures detail sheet: reasoning + live market depth */
function rpFdClose(){document.getElementById('rpFd').style.display='none';window.__rpFdFid=null;}
function rpFutOpen(fid){
 var r=document.querySelector('.futrow[data-fid="'+fid+'"]');if(!r)return;
 window.__rpFdFid=fid;var _fid=fid;  /* swarm round 2 race guard: late fetch callbacks for a closed/superseded row write NOTHING */
 var sh=document.getElementById('rpFd');var bx=document.getElementById('rpFdBox');
 var team=r.dataset.team,mkt=r.dataset.mkt,entry=r.dataset.entry,fair=r.dataset.fair,prob=r.dataset.prob,res=r.dataset.res,units=r.dataset.units,note=r.dataset.note;
 var h='<h3>'+team+'</h3><div class="rp-sub">'+mkt+'</div>';
 h+='<div class="rp-bet"><b>Why this pick</b><div style="margin-top:4px">Carded at <b>'+entry+'</b>'+(fair?' - our fair price was <b>'+fair+'</b>':'')+(prob?' (we rate it ~'+Math.round(parseFloat(prob)*100)+'% vs the '+entry+' implied price)':'')+'. The gap between our number and the market price is the edge; we sized '+(units||'2')+'u on it.</div>'+(note?'<div style="margin-top:4px;color:#9A9AA3">'+note+'</div>':'')+(res?'<div style="margin-top:4px;color:#9A9AA3">Resolves: '+res+'</div>':'')+'</div>';
 h+='<div class="rp-bet" id="rpFdLive"><b>Live market</b><div style="margin-top:4px" id="rpFdLiveBody">loading...</div></div>';
 bx.innerHTML=h+'<button class="rp-btn ghost" onclick="rpFdClose()">Close</button>';
 sh.style.display='flex';
 var slug=r.dataset.pslug,kw=(r.dataset.pkw||'').toLowerCase();
 if(r.dataset.ksrc==='kalshi'){rpFdRenderLive(r);return;}  /* 9/27: seeded Kalshi sheet FIRST (server-verified quote) - proxy only for non-seeded rows */
 var kt=r.dataset.kalticker;
 if(kt){var b0=document.getElementById('rpFdLiveBody');if(b0){b0.style.opacity='.55';b0.textContent='live data unavailable';}return;}  /* C-3: a Kalshi row without a seeded server-read quote shows no live price - never one fetched through a third-party relay */
 if((window.__rpFutMkts||{})[slug]){rpFdRenderLive(r);return;}
 var _ac2=new AbortController();setTimeout(function(){_ac2.abort();},8000);
 fetch('https://gamma-api.polymarket.com/events?slug='+slug,{signal:_ac2.signal}).then(function(r2){return r2.json();}).then(function(ev){
  if(window.__rpFdFid!==_fid)return;var mkts=(ev&&ev[0]&&ev[0].markets)||[];(window.__rpFutMkts=window.__rpFutMkts||{})[slug]=mkts;
  rpFdRenderLive(r);
 }).catch(function(){if(window.__rpFdFid!==_fid)return;var b=document.getElementById('rpFdLiveBody');if(b){b.style.opacity='.55';b.textContent='live data unavailable';}});
}
/* shared sheet live renderer - driven by the 2s tick cache so the open sheet rides the tick;
   source death shows a dimmed honest label instead of a stale price (his Sep 26 rule) */
function rpFdRenderLive(r){
 var b=document.getElementById('rpFdLiveBody');if(!b)return;
 if(r.dataset.ksrc==='kalshi'){var _kc=parseFloat(r.dataset.kc||'0');if(!(_kc>0&&_kc<100)){b.style.opacity='.55';b.textContent='live data unavailable';return;}
  var _ml=_kc>=50?-Math.round(_kc/(100-_kc)*100):Math.round((100-_kc)/_kc*100);
  var _e=r.dataset.entry||'+0',_eMl=parseInt(_e.replace('+',''),10)||100,_eImp=_eMl>0?100/(_eMl+100):(-_eMl)/((-_eMl)+100),_p=_kc/100;
  var _mv=_p>_eImp+0.005?'&#9650; shortened':(_p<_eImp-0.005?'&#9660; drifted':'steady');
  b.style.opacity='';b.innerHTML='Live on Kalshi (ask) <b>'+(_ml>0?'+':'')+_ml+'</b> ('+_kc.toFixed(1)+'%) &middot; '+_mv+' vs entry '+_e+' &middot; refreshes each site rebuild';return;}  /* 9/27 futures live-odds: Kalshi-sourced, never .com gamma */

 var slug=r.dataset.pslug,kw=(r.dataset.pkw||'').toLowerCase(),entry=r.dataset.entry||'+0';
 var ok=((window.__rpPolyOkByFid||{})[r.dataset.fid])||0;
 if(!ok){b.style.opacity='.55';b.textContent='live data unavailable';return;}  /* never delivered: say so, no fake timestamp */
 if((Date.now()-ok)>30000){b.style.opacity='.55';if(!b.dataset.live){b.textContent='live data unavailable';return;}if(!b.querySelector('.futlk')){b.insertAdjacentHTML('beforeend',' <span class="futlk" style="font-size:11px;color:#8a8f98;font-weight:600">&middot; last known</span>');}return;}  /* swarm round 2: dim-only applies to CONFIRMED prices; an unconfirmed placeholder resolves to explicit unavailable - loading never persists */
 b.style.opacity='';var _lk2=b.querySelector('.futlk');if(_lk2)_lk2.remove();
 var mkts=(window.__rpFutMkts||{})[slug]||[];
 var m=null;for(var i=0;i<mkts.length;i++){if((mkts[i].question||'').toLowerCase().indexOf(kw)>=0){m=mkts[i];break;}}
 if(!m){b.textContent='market not found';return;}
 try{
  var outs=JSON.parse(m.outcomes||'[]'),pr=JSON.parse(m.outcomePrices||'[]'),idx=0;
  for(var j=0;j<outs.length;j++){if(String(outs[j]).toLowerCase()==='yes'){idx=j;break;}}
  var p=parseFloat(pr[idx]);if(!(p>0&&p<1)){b.textContent='live data unavailable';return;}
  var c=p*100;
  var ml=c>=50?-Math.round(c/(100-c)*100):Math.round((100-c)/c*100);
  var eMl=parseInt(String(entry).replace('+',''),10)||100;
  var eImp=eMl>0?100/(eMl+100):(-eMl)/((-eMl)+100);
  var d=(p-eImp)*100;
  var arrow=d>0.5?'<span style="color:#3ecf6f">&#9650; '+d.toFixed(1)+' pts since entry</span>':(d<-0.5?'<span style="color:#e5484d">&#9660; '+Math.abs(d).toFixed(1)+' pts since entry</span>':'flat vs entry');
  var v24=m.volume24hr?('$'+Math.round(m.volume24hr).toLocaleString()+' traded in last 24h'):'';
  var liq=m.liquidity?(' &middot; $'+Math.round(m.liquidity).toLocaleString()+' liquidity'):'';
  var d1=(m.oneDayPriceChange!=null)?((m.oneDayPriceChange*100>=0?'+':'')+(m.oneDayPriceChange*100).toFixed(1)+' pts last 24h'):'';
  b.dataset.live='1';b.innerHTML='Live on Polymarket <b>'+(ml>0?'+':'')+ml+'</b> ('+c.toFixed(1)+'%) &middot; '+arrow+'<div style="margin-top:4px;color:#9A9AA3">'+[d1,v24+liq].filter(Boolean).join(' &middot; ')+'</div>';
 }catch(e){b.textContent='live data unavailable';}
}
</script>
__FUTPOLL__<script src="myprofile.js?v=__BUILD__"></script><script data-goatcounter="https://rixpicks.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script><script>window.rpGcEvent=function(p,flag){var pend=window.__rpGcPend=window.__rpGcPend||{};if(pend[p])return;pend[p]=1;var n=0;var go=function(){try{if(flag&&localStorage.getItem(flag)){pend[p]=0;return;}if(window.goatcounter&&goatcounter.count){goatcounter.count({path:p,event:true});if(flag){try{localStorage.setItem(flag,'1');}catch(e){}}pend[p]=0;}else if(n++<20)setTimeout(go,1500);else pend[p]=0;}catch(e){pend[p]=0;if(n++<20)setTimeout(go,3000);}};go();};</script></body></html>'''
def _fut_gate_js(table):
    # Futures-page offer gate: the same arm-level legality table and state resolution as Home
    # (rpBookLive / rpFreshState). A Polymarket chip renders only where that arm is live for the
    # visitor's verified state; an unresolved state gets the prediction-market default set, as on
    # Home. Entry and tracked prices on each row are record prose, not offers, and stay visible.
    return ('<script>(function(){var RP_LEGAL_STATE='+json.dumps(table,sort_keys=True)+',RP_PM_DEFAULT=["KAL","POLY","DKP","FDP"];'
      'function rpBookLive(b,st){if(!st)return RP_PM_DEFAULT.indexOf(b)!==-1;var L=RP_LEGAL_STATE[st];return L?L.indexOf(b)!==-1:false;}'
      'function rpFreshState(){try{var st=localStorage.getItem("rp_state"),src=localStorage.getItem("rp_state_src"),ts=+(localStorage.getItem("rp_state_ts")||0);return (st&&src==="gps"&&ts&&Date.now()-ts<=43200000)?st:"";}catch(e){return "";}}'
      'function rpFutGate(st){var hid=0;Array.prototype.forEach.call(document.querySelectorAll(".futpoly[data-book]"),function(a){var on=rpBookLive(a.getAttribute("data-book"),st);var w=a.parentNode;var t=(w&&w.children&&w.children.length===1)?w:a;t.style.display=on?"":"none";if(!on)hid++;});return hid;}'
      'window.rpFutGate=rpFutGate;rpFutGate(rpFreshState());'
      'window.addEventListener("storage",function(e){if(e.key==="rp_state"||e.key==="rp_state_src"||e.key==="rp_state_ts")rpFutGate(rpFreshState());});'
      '})();</script>')
def build_futures_page(css,build_sha):
    if not FUT: return None
    import os as _os2
    _REGALL=json.load(open(_os2.path.join(_os2.path.dirname(__file__),'..','config_leagues.json')))['leagues']
    BALL={'NFL':'&#127944;','MLB':'&#9918;','NBA':'&#127936;','NHL':'&#127954;','WTA':'&#127934;','ATP':'&#127934;','CFB':'&#127944;','WNBA':'&#127936;','NCAAB':'&#127936;','MLS':'&#9917;','NWSL':'&#9917;','PGA':'&#9971;','NASCAR':'&#127950;','UFC':'&#129354;','Boxing':'&#129354;'}
    rows=[]
    seen_lg=set()
    settled_rows=[]
    for f in FUT:
        _st=f.get('settlement')
        if _st:
            # append-only settlement record: the original entry fields stay as carded; live quotes are never rendered for a settled ticket
            _res=str(_st.get('result','')).upper()
            _col='#e5484d' if _res=='LOST' else ('#3ecf6f' if _res=='WON' else '#8a8f98')
            _ur=_st.get('units_result')
            _urs=('%+gu'%_ur) if isinstance(_ur,(int,float)) else ''
            settled_rows.append('<div class="futrow" data-fid="%s" data-settled="1" style="padding:12px 0;border-bottom:1px solid rgba(127,127,127,.18)">'
              '<div style="display:flex;justify-content:space-between;align-items:baseline;gap:10px"><span style="font-weight:700">%s &middot; %s</span>'
              '<span style="font-weight:700;color:%s;white-space:nowrap">SETTLED - %s</span></div>'
              '<div style="font-size:12px;color:#8a8f98;margin-top:2px">%s &middot; entry %s &middot; %su%s</div>'
              '<div style="font-size:12px;margin-top:3px;color:#8a8f98">%s</div></div>'
              %(html.escape(f['id']),html.escape(f['team']),html.escape(f['market']),_col,html.escape(_res),html.escape(f['league']),html.escape(f['odds']),f.get('units',2),(' &middot; result '+_urs+' (signal tracking, not money)') if _urs else '',html.escape(_st.get('note',''))))
            continue
        lg=f.get('league','Other')
        if lg not in seen_lg:
            seen_lg.add(lg)
            rows.append('<div class="sect" style="margin-top:18px">%s %s</div>'%(BALL.get(lg,'&#127937;'),html.escape(lg)))
        # owner 9/27 9:00 (supersedes 8:25 .us-only): .us first, .com fills markets .us lacks.
        # PRICE-VENUE LOCK: the chip's price comes from the venue it opens, never mixed.
        _furl=_poly_us_url(f.get('poly_slug','')) if f.get('poly_slug') else ''
        if _furl and not _link_alive(_furl):
            print(f"LINK DROP: futures {f.get('team')} dead/generic .us destination: {_furl}", file=sys.stderr)
            _furl=''
        _pus=(f.get('polymarket_us') or {})
        _pcom=(f.get('polymarket_com') or {})
        _flink=''
        if _furl:
            _flbl='Polymarket'+((' '+c2ml(_pus['cents'])) if isinstance(_pus.get('cents'),(int,float)) else '')
            _flink=('<div style="margin-top:6px"><a class="chip futpoly"%s href="%s" data-book="POLY" data-sb="%s" target="_blank" rel="noreferrer">%s</a></div>'%(bkstyle('POLY'),html.escape(_furl),html.escape(_furl),html.escape(_flbl)))
        elif _pcom.get('url') and _pcom.get('verified') and isinstance(_pcom.get('cents'),(int,float)) and 0<_pcom['cents']<100:
            if _link_alive(_pcom['url']):
                _flink=('<div style="margin-top:6px"><a class="chip futpoly"%s href="%s" data-book="POLY" data-sb="%s" target="_blank" rel="noreferrer">Polymarket %s</a></div>'%(bkstyle('POLY'),html.escape(_pcom['url']),html.escape(_pcom['url']),html.escape(c2ml(_pcom['cents']))))
            else:
                print(f"LINK DROP: futures {f.get('team')} dead/generic .com destination: {_pcom['url']}", file=sys.stderr)
        # 9/27 owner instruction: futures odds live on-site. Server-seeded Kalshi ask (futures_quotes.py
        # at refresh) owns the numbers - no client poll (Kalshi sends no CORS header; proxy tick removed 9/27 per main); no quote -> locked entry, never blank.
        _kq=(f.get('kalshi_quote') or {})
        _kqok=(_kq.get('status')=='active' and isinstance(_kq.get('ask_c'),(int,float)) and 0<_kq['ask_c']<100)
        _fut_live=c2ml(_kq['ask_c']) if _kqok else f['odds']
        _kqattrs=(' data-ksrc="kalshi" data-kc="%d"'%round(_kq['ask_c'])) if _kqok else ''
        _ktick=_kq.get('ticker','') if _kqok else f.get('kalshi_ticker','')
        _futmove=''
        if _kqok:
            try:
                _eMl=int(str(f['odds']).replace('+',''))
                _eImp=(100/(_eMl+100)) if _eMl>0 else ((-_eMl)/((-_eMl)+100))
                _p=float(_kq['ask_c'])/100
                if _p>_eImp+0.005: _futmove='<span style="color:#3ecf6f">&#9650; shortened from %s (%.1f%% &rarr; %.1f%%)</span>'%(html.escape(f['odds']),_eImp*100,_p*100)
                elif _p<_eImp-0.005: _futmove='<span style="color:#e5484d">&#9660; drifted from %s (%.1f%% &rarr; %.1f%%)</span>'%(html.escape(f['odds']),_eImp*100,_p*100)
                else: _futmove='steady vs entry %s (%.1f%%)'%(html.escape(f['odds']),_eImp*100)
            except Exception: _futmove=''
        rows.append(('<div class="futrow" data-fid="%s" data-pslug="%s" data-pkw="%s" data-kalticker="%s"%s data-entry="%s" data-team="%s" data-mkt="%s" data-fair="%s" data-prob="%s" data-res="%s" data-units="%s" data-note="%s" style="padding:12px 0;border-bottom:1px solid rgba(127,127,127,.15)">'
        '<div style="display:flex;justify-content:space-between;align-items:baseline;gap:10px">'
        '<span style="font-weight:700">'+('<img src="https://a.espncdn.com/i/teamlogos/'+_REGALL.get(f.get('league',''),{}).get('logo_dir','')+'/500/'+f.get('abbr','')+'.png" style="width:20px;height:20px;vertical-align:-4px;margin-right:7px" onerror="this.remove()">' if f.get('abbr') and _REGALL.get(f.get('league',''),{}).get('logo_dir') else '')+'%s</span>'
        '<span style="white-space:nowrap"><span class="futsrc" style="font-size:10px;color:#8a8f98;font-weight:600;letter-spacing:.04em;margin-right:6px;vertical-align:1px">%s</span><span class="futlive" style="font-weight:700;color:#3aa895;opacity:%s">%s</span><button class="futdots" onclick="rpFutOpen(this.getAttribute(\'data-f\'))" data-f="%s" style="background:none;border:none;color:#8a8f98;font-size:16px;padding:2px 2px 2px 8px;cursor:pointer;vertical-align:1px">&#8943;</button></span></div>'
        '<div style="font-size:12px;color:#8a8f98;margin-top:2px">%s &middot; entry %s &middot; %su%s</div>'
        + ('<div style="font-size:12px;margin-top:3px;color:#d8a23a">&#8646; pick changed from %s (%s)</div>'%(html.escape(f['changed_from']['team']),html.escape(f['changed_from']['odds'])) if f.get('changed_from') else '')
        + '%s'
        + '<div class="futmove" style="font-size:12px;margin-top:3px;color:#8a8f98">%s</div></div>')
        %(html.escape(f['id']),html.escape(f.get('poly_slug','')),html.escape(f.get('poly_kw','')),html.escape(_ktick),_kqattrs,html.escape(f['odds']),
          html.escape(f['team']),html.escape(f['market']),html.escape(f.get('fair','')),html.escape(str(f.get('prob',''))),html.escape(f.get('res','')),str(f.get('units',2)),html.escape(f.get('note','')),
          html.escape(f['team']),('KALSHI ASK' if _kqok else 'CARDED ENTRY'),('' if _kqok else '.55'),html.escape(_fut_live),html.escape(f['id']),html.escape(f['market']),html.escape(f['odds']),f.get('units',2),(' &middot; '+html.escape(f['note']) if f.get('note') else ''),_flink,_futmove))
    if settled_rows:
        rows.append('<div class="sect" style="margin-top:18px">Settled</div>')
        rows.extend(settled_rows)
    _FUTPOLL="""<script>(function(){
function _faml(c){var q=c/100;if(!(q>0&&q<1))return"";return q>=0.5?String(Math.round(-100*q/(1-q))):"+"+String(Math.round(100*(1-q)/q));}
function _fpt(iso){try{return new Date(iso).toLocaleString("en-US",{timeZone:"America/Los_Angeles",hour:"numeric",minute:"2-digit"});}catch(e){return"";}}
function _fmv(entry,c){var eMl=parseInt(String(entry).replace("+",""),10)||100;var eImp=eMl>0?100/(eMl+100):(-eMl)/((-eMl)+100);var p=c/100;
 if(p>eImp+0.005)return '<span style="color:#3ecf6f">&#9650; shortened from '+entry+' ('+(eImp*100).toFixed(1)+'% &rarr; '+(p*100).toFixed(1)+'%)</span>';
 if(p<eImp-0.005)return '<span style="color:#e5484d">&#9660; drifted from '+entry+' ('+(eImp*100).toFixed(1)+'% &rarr; '+(p*100).toFixed(1)+'%)</span>';
 return 'steady vs entry '+entry+' ('+(eImp*100).toFixed(1)+'%)';}
function rpFutPoll(){fetch("futures.json?cb="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(rows){
 var asof="";
 (rows||[]).forEach(function(f){
  var kq=f&&f.kalshi_quote;if(!kq||kq.status!=="active"||!(kq.ask_c>0&&kq.ask_c<100))return;
  var el=document.querySelector('.futrow[data-fid="'+f.id+'"]');if(!el)return;
  el.dataset.kc=String(kq.ask_c);
  var lv=el.querySelector(".futlive");if(lv){lv.textContent=_faml(kq.ask_c);lv.style.opacity="";}
  var mv=el.querySelector(".futmove");if(mv)mv.innerHTML=_fmv(el.dataset.entry||"+0",kq.ask_c);
  if(kq.quoted_at&&kq.quoted_at>asof)asof=kq.quoted_at;
  var pc=f.polymarket_com;
  if(pc&&pc.quoted_at&&pc.quoted_at>asof)asof=pc.quoted_at;
  if(pc&&pc.verified&&typeof pc.cents==="number"&&pc.cents>0&&pc.cents<100){var pel=el.querySelector(".futpoly");if(pel)pel.textContent="Polymarket "+_faml(pc.cents);}
 });
 if(asof){
  var age=Date.now()-new Date(asof).getTime();
  var stale=!(age>=0&&age<12*60*1000); /* promise is ~5 min - 12 min = honest slack, never stale-as-live */
  var _nw=new Date(),_off=_nw.getUTCHours()>=7&&_nw.getUTCHours()<16,_cl=Date.UTC(_nw.getUTCFullYear(),_nw.getUTCMonth(),_nw.getUTCDate(),7);
  var paused=stale&&_off&&new Date(asof).getTime()>=_cl-20*60*1000; /* quoter runs 9 AM - midnight PT; last quote is from that window = scheduled pause, not a delay */
  /* tester 9:57: never replace the parent node - it deleted #rpFutAsOf and the label could
     never recover on fresh quotes. Preserve the spans, update text only. */
  var iv=document.getElementById("rpFutAsOf"),_fpre=document.getElementById("rpFutPre"),_ftl=document.getElementById("rpFutTail");
  if(iv){iv.textContent=_fpt(asof);
    if(_fpre)_fpre.textContent=stale?'Quotes as of ':'Live quotes as of ';
    if(_ftl)_ftl.innerHTML=paused?' PT &middot; quotes refresh 9 AM - midnight PT, showing last verified prices':(stale?' PT &middot; refresh delayed - showing last verified prices':' PT &middot; refresh every ~5 min');}
  var fl=document.querySelectorAll(".futlive,.futmove,.futpoly");
  for(var i=0;i<fl.length;i++)fl[i].style.opacity=stale?".55":"";
 }
}).catch(function(){
 var iv=document.getElementById("rpFutAsOf"),_fpre=document.getElementById("rpFutPre"),_ftl=document.getElementById("rpFutTail");
 if(iv)iv.textContent='';
 if(_fpre)_fpre.textContent='Quotes unavailable';
 if(_ftl)_ftl.innerHTML=' - refresh delayed';
 var fl=document.querySelectorAll(".futlive,.futmove,.futpoly");
 for(var i=0;i<fl.length;i++)fl[i].style.opacity=".55";
});}
rpFutPoll();setInterval(rpFutPoll,60000); /* server fast-loop owns the file; page just mirrors it - never ticks the exchange directly */
})();</script>"""+_fut_gate_js(TABLE)
    try:
        import datetime as _dt2
        from zoneinfo import ZoneInfo as _ZI2
        _qts=[(f.get('kalshi_quote') or {}).get('quoted_at') for f in FUT]
        _qts=[q for q in _qts if q]
        _asof=_dt2.datetime.fromisoformat(max(_qts)).astimezone(_ZI2('America/Los_Angeles')).strftime('%I:%M %p').lstrip('0') if _qts else 'unavailable'
    except Exception: _asof='unavailable'
    pg=FUTURES_TMPL
    for tok,val in [('__CSS__',css),('__FUTASOF__',_asof),('__FUTPOLL__',_FUTPOLL),('__ROWS__',''.join(rows)),('__COUNT__',str(len([_x for _x in FUT if not _x.get('settlement')]))),('__BUILD__',build_sha),('__RPARB__',ARB_INJECT)]:
        pg=pg.replace(tok,val)
    return pg
_fp=build_futures_page(_css,build_sha)
_pages=0
if _fp:
    # Sep 26 builder fix: futures page must land in the OUTPUT dir like every other page -
    # writing to cwd silently dropped it from candidate builds (and clobbered the repo copy on test runs).
    open(os.path.join(os.path.dirname(out) or '.','futures.html'),'w').write(scrub_shipped(_fp))
    print('written: futures.html',len(_fp))
    _pages+=1
for _fn,_html in build_team_pages(man,_css,build_sha).items():
    open(os.path.join(os.path.dirname(out) or '.',_fn),'w').write(scrub_shipped(_html))
    print('written:',_fn,len(_html))
    _pages+=1
# When the current card is empty, maintain the last numbered game-page family from
# its exact content-addressed manifest. Never silently rebind game-N to a different event.
_game_manifest=man
if not man.get('picks'):
    import glob as _game_glob
    def _numbered_ids(m):
        return {int(p.get('num') or 0):str((p.get('game') or {}).get('eid') or '') for p in m.get('picks',[]) if (p.get('game') or {}).get('eid')}
    _existing={}
    for old in _game_glob.glob(os.path.join(os.path.dirname(out) or '.','game-*.html')):
        match=re.search(r'game-([0-9]+)\.html$',old)
        eid=re.search(r'<div class="pick"[^>]*data-eid="([^"]+)"',open(old).read()) if match else None
        if match and eid: _existing[int(match.group(1))]=eid.group(1)
    if _existing:
        _matches=[]
        for snap in _game_glob.glob('manifests/manifest-*.json'):
            try:
                m=json.load(open(snap)); by_eid={str((p.get('game') or {}).get('eid') or ''):p for p in m.get('picks',[])}
                if len(_existing)==len(by_eid) and set(_existing.values())==set(by_eid):
                    # Page numbering has changed across prior card builds. The SERVED page's
                    # event ID owns that URL; rebind pick number to the event, not stale order.
                    restored=[]
                    for num,eid in sorted(_existing.items()):
                        pick=dict(by_eid[eid]);pick['num']=num;restored.append(pick)
                    m=dict(m);m['picks']=restored
                    _matches.append((os.path.getmtime(snap),m))
            except Exception: pass
        if _matches: _game_manifest=max(_matches,key=lambda x:x[0])[1]
        else: print('HISTORICAL GAME HOLD: no exact event-set snapshot for numbered pages',file=sys.stderr)
_game_pages=build_game_pages(_game_manifest,_css,build_sha)
for _fn,_html in _game_pages.items():
    open(os.path.join(os.path.dirname(out) or '.',_fn),'w').write(scrub_shipped(_html))
    print('written:',_fn,len(_html))
    _pages+=1
for _fn in _retire_game_pages(os.path.dirname(out) or '.',set(_game_pages),_css):
    print('retired:',_fn,'(not on the current card)')
os.makedirs(os.path.join(os.path.dirname(out) or '.','slates'),exist_ok=True)
open(os.path.join(os.path.dirname(out) or '.','slates','game_routes.json'),'w').write(json.dumps(_GAME_ROUTES,sort_keys=True))
print('written: slates/game_routes.json',len(_GAME_ROUTES),'carded routes')
if os.environ.get('RP_PUBLISH')=='1':
    import datetime as _dt
    _ts=_dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
    _hp=os.path.join(os.path.dirname(out) or '.','price_history.jsonl')
    with open(_hp,'a') as _hf:
        for _hr in HIST.values():
            _r={'ts':_ts}; _r.update(_hr); _hf.write(json.dumps(_r)+'\n')
    print('history appended:',len(HIST),'games ->',_hp)
if man.get('units_ledger'): print('units reconciliation:',man['units_ledger'],file=sys.stderr)
print('written:',out,len(page),'design v'+RP_DESIGN,'build',build_sha)
# process gap (main, Sep 27): every build leaves a content-addressed snapshot of the manifest it
# built from in manifests/ - the Sep 25 8-game card shipped from an uncommitted /tmp manifest and
# orphaned (game-4..11 with no recoverable source). Content-hash naming dedupes: rebuilds with an
# unchanged manifest reuse the file, so refresh cycles add no commit noise; any add-all commit
# path (publish.yml, refresh.sh, agent payload) carries the snapshot automatically.
import hashlib as _hl2
_mby=open(os.path.abspath(sys.argv[1]),'rb').read()
os.makedirs('manifests',exist_ok=True)
_msn=os.path.join('manifests','manifest-'+_hl2.sha256(_mby).hexdigest()[:12]+'.json')
if not os.path.exists(_msn):
    open(_msn,'wb').write(_mby)
    print('manifest snapshot:',_msn,file=sys.stderr)

# J-106: persist freshly resolved book links so refresh rebuilds can never strip shipped chips.
# Sep 26 chaos drill: ledger writes are OPT-IN (RP_PUBLISH=1, set by publish.yml on approve=true) -
# candidate builds never touch the ledger, and a failed write fails LOUDLY (a silent miss kills
# both the freeze defense and the carryover screen).
if os.environ.get('RP_PUBLISH')=='1':
    try:
        for _k,_v in NEWSHIPPED.items():
            SHIPPED.setdefault(_k,{}).update(_v)
        if NEWSHIPPED:
            json.dump(SHIPPED,open('shipped_books.json','w'),indent=1)
            print(f'shipped_books ledger: {len(NEWSHIPPED)} game(s) persisted', file=sys.stderr)
        open('shipped_pick_hash.txt','w').write(_PC_HASH+'\n')
        print(f'pick-content hash persisted: {_PC_HASH[:12]}... -> shipped_pick_hash.txt', file=sys.stderr)
    except Exception as _e:
        print(f'LEDGER WRITE FAILED: shipped_books.json not persisted ({type(_e).__name__}: {_e}) - J-106/J-101 defenses degraded', file=sys.stderr)
        sys.exit(4)

# Guaranteed build-level audit record (verifier Sep 26): EXACTLY ONE URF line per build invocation,
# clean or not. Branch _urf lines above are per-choice detail; this is the deploy-affecting summary
# and it fires unconditionally - a clean build can never leave an empty audit trail.
_urf("EXECUTE","C=3 F=3 R=2 U=1 V=3 CE=1 T=med",f"build {build_sha} complete",f"{_pages+1} pages written (index + {_pages} secondary); arbiter v3.1 baked; registry 1.8 verified; ledger {'persisted' if os.environ.get('RP_PUBLISH')=='1' else 'untouched (candidate build)'}")
