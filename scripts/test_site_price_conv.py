#!/usr/bin/env python3
"""The site's chip price conversion (rpC2ML for display, rpC2MLn for the star's comparisons) reads the
exact price, the way the card does (core/units.cents_to_american: half-up, 50c is +100).

Before: both rounded the price to a whole cent first, so a 51.4c POLY quote showed -104 where the
exact price is -106, a book's -105 (51.22c) read as 51c, and 50c read as -100. This drives the
builders' own JS (all three copies, which must agree; the two v2 builders stay byte-identical)
through node over every 0.1c from 0.1c to 99.9c, plus exact sportsbook prices, and compares with
core.units.cents_to_american. Labels outside the American range (whole cents of 0 or 100, or
|American| > 1000) are unchanged: those still show as whole cents.
Run: python3 scripts/test_site_price_conv.py   (exit 1 on any failure)
"""
import json, os, re, shutil, subprocess, sys
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core.units import cents_to_american  # noqa: E402

failures = []
def check(label, ok, detail=''):
    if not ok:
        failures.append(label + (': ' + str(detail)[:300] if detail != '' else ''))
    print(f"{'OK  ' if ok else 'FAIL'} {label}" + ('' if ok or detail == '' else f'  [{str(detail)[:300]}]'))

if not shutil.which('node'):
    print('node not found'); sys.exit(1)

BUILDERS = ['scripts/build_gh_page_v2.py', 'scripts/_build_nocanon_v2.py', 'scripts/build_gh_page.py']
srcs = {b: open(os.path.join(ROOT, b)).read() for b in BUILDERS}
check('the v2 builder twins are byte-identical', srcs[BUILDERS[0]] == srcs[BUILDERS[1]])

def js_of(src):
    m = re.search(r"function rpC2A\(c\)\{\{.*?function rpC2MLn\(c\)\{\{.*?\}\}", src, re.S)
    return m.group(0).replace('{{', '{').replace('}}', '}') if m else None

def book_cents(american):
    a = Decimal(american)
    return (Decimal(100) * -a / (-a + 100)) if a < 0 else (Decimal(10000) / (a + 100))

grid = [Decimal(i) / 10 for i in range(1, 1000)]
books = [-105, -110, -115, -120, -125, -150, -200, -104, -101, +101, +105, +110, +120, +150, +200, +300]
inputs = [str(c) for c in grid] + [repr(float(book_cents(a))) for a in books] + ['50', '"51.4"', '0', '100', '0.4', '99.6']

def expected(c):
    w = int((c + Decimal('0.5')).to_integral_value(rounding='ROUND_FLOOR'))  # Math.round on a positive value
    if w <= 0:
        return None
    if w >= 100:
        return f'{w}c'
    if not (Decimal(0) < c < Decimal(100)):
        return None
    m = cents_to_american(c)
    return f'{w}c' if abs(m) > 1000 else m

def expected_n(c):
    w = int((c + Decimal('0.5')).to_integral_value(rounding='ROUND_FLOOR'))
    if w <= 0 or w >= 100 or not (Decimal(0) < c < Decimal(100)):
        return None
    return cents_to_american(c)

exp_ml, exp_n = [], []
for s in inputs:
    c = Decimal(json.loads(s)) if s.startswith('"') else Decimal(s)
    exp_ml.append(expected(c)); exp_n.append(expected_n(c))

for b in BUILDERS:
    js = js_of(srcs[b])
    check(f'{b}: rpC2A/rpC2ML/rpC2MLn present', js is not None)
    if js is None:
        continue
    prog = js + '\nconsole.log(JSON.stringify([' + ','.join(f'[rpC2ML({s}),rpC2MLn({s})]' for s in inputs) + ']));'
    r = subprocess.run(['node', '-e', prog], capture_output=True, text=True, timeout=60)
    check(f'{b}: JS runs', r.returncode == 0, r.stderr[-300:])
    if r.returncode:
        continue
    got = json.loads(r.stdout)
    bad = [(inputs[i], got[i][0], exp_ml[i]) for i in range(len(inputs)) if got[i][0] != exp_ml[i]]
    check(f'{b}: display price equals the card rule on {len(inputs)} prices', not bad, bad[:6])
    badn = [(inputs[i], got[i][1], exp_n[i]) for i in range(len(inputs)) if got[i][1] != exp_n[i]]
    check(f'{b}: comparison price equals the card rule wherever it is a number', not badn, badn[:6])
    named = {inputs.index('51.4'): -106, inputs.index('50'): 100, inputs.index('"51.4"'): -106}
    check(f'{b}: 51.4c is -106, not -104; 50c is +100; a cents string reads the same',
          all(got[i][0] == v and got[i][1] == v for i, v in named.items()), [(inputs[i], got[i]) for i in named])
    k105 = inputs.index(repr(float(book_cents(-105))))
    check(f'{b}: a book -105 (51.22c) round-trips to -105', got[k105] == [-105, -105], got[k105])

print(f'\n{"ALL PASS" if not failures else str(len(failures)) + " FAILED"}')
sys.exit(1 if failures else 0)
