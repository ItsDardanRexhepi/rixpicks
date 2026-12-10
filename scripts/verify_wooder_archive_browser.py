#!/usr/bin/env python3
"""Browser checks for the 14 selection-only Wooder archive rows.

Run with Python Playwright and a Chromium install (set CHROME to use system Chrome).
"""
import json
import os
import re
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
COHORT = {'w1011-atd24': 13, 'w1011-bal3': 3, 'w1019-multi4': 4, 'w1019-multi6': 6,
          'k1102-nba2': 2, 'k1102-nfl1': 1, 'w1107-nba5': 5, 'w1112-c1': 9,
          'w1112-c2': 8, 'w1112-c3': 6, 'w1112-c4': 4, 'w1112-c5': 13, 'w1112-c6': 24,
          'w1112-c7': 0}
NOT_PLACED = {'w1011-atd24', 'w1011-bal3'}

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def main():
    archive = json.loads((ROOT / 'slates/past_tickets.json').read_text())['entries']
    overlay = json.loads((ROOT / 'slates/nfl_20261108_archive.json').read_text())['entries']
    active = json.loads((ROOT / 'slates/wooder_tickets.json').read_text())['tickets']
    rows = {e['id']: e for e in archive if e['id'] in COHORT}
    assert rows.keys() == COHORT.keys()
    assert not COHORT.keys() & {e['id'] for e in active + overlay}
    for id_, row in rows.items():
        assert set(row) == {'id', 'kind', 'title', 'date', 'author', 'bought', 'status', 'selection_only',
                            'placement_provenance', 'result', 'reason', 'archived_at', 'legs', 'source_urls'}
        assert row['selection_only'] and row['bought'] is False and row['status'] == 'NOT PLACED'
        assert row['placement_provenance'] == ('not_placed' if id_ in NOT_PLACED else 'reported')
        assert all(set(leg) == {'player', 'market', 'league', 'status', 'matchup'} and leg['status'] in ('won', 'lost') for leg in row['legs'])
        assert sum(leg['status'] == 'won' for leg in row['legs']) == COHORT[id_]
        assert row['result'] == ('won' if COHORT[id_] == len(row['legs']) else 'lost')
        assert not re.search(r'\$\s?\d', json.dumps(row))
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    site = f'http://127.0.0.1:{server.server_port}'
    with sync_playwright() as playwright:
        launch = {'args': ['--no-sandbox']}
        if os.environ.get('CHROME'):
            launch['executable_path'] = os.environ['CHROME']
        browser = playwright.chromium.launch(**launch)
        for enhanced, with_overlay in ((False, False), (True, False), (False, True), (True, True)):
            page = browser.new_page(viewport={'width': 1200, 'height': 920})
            page.add_init_script("sessionStorage.setItem('rp_intro_seen','1')")
            page.route('**/*', lambda route: route.continue_() if route.request.url.startswith(site) and (enhanced or 'rp-slip-adapter.js' not in route.request.url) else route.abort())
            if not with_overlay:
                def delay_overlay(route):
                    reply = route.fetch()
                    data = re.sub(r'<script src="active-day\.js\?[^"]+"></script>', '', reply.text(), count=1)
                    route.fulfill(response=reply, body=data)
                page.route('**/index.html', delay_overlay)
            page.goto(site + '/index.html#past', wait_until='domcontentloaded')
            page.wait_for_selector('#rpPastBox .hp-tk', state='attached')
            fallback = page.locator('#rpPastBox .hp-tk')
            if enhanced:
                page.wait_for_selector('#rpxPastGrid .rpx-cell', state='attached')
                enhanced_cards = page.locator('#rpxPastGrid .rpx-cell')
                assert enhanced_cards.count() == fallback.count()
            ids = page.locator('#rpPastBox').evaluate('box => box.rpArchiveEntries.map(e => e.id)')
            assert len(ids) == fallback.count()
            assert set(ids) == {e['id'] for e in archive + (overlay if with_overlay else [])}
            for id_, row in rows.items():
                i = ids.index(id_)
                raw = fallback.nth(i)
                want = 'Not placed' if id_ in NOT_PLACED else 'Placement reported'
                assert raw.locator('.hp-tag').text_content() == want
                assert raw.locator('.hp-res').text_content() == row['result'].upper()
                assert raw.locator('.hp-legs li.hit').count() == COHORT[id_]
                assert raw.locator('.hp-legs li.miss').count() == len(row['legs']) - COHORT[id_]
                assert not re.search(r'\$\s?\d', raw.text_content())
                if enhanced:
                    card = enhanced_cards.nth(i)
                    text = card.text_content()
                    assert want + ' · Wooder Ice' in text, text[:400]
                    assert card.locator('.rp-stamp').text_content().lower() == row['result']
                    assert card.locator('.rp-total').count() == 0 and not re.search(r'\$\s?\d', text)
            # Legacy entries never moved to the new placement classification; result and placement filters still work.
            assert all(fallback.nth(i).get_attribute('data-placed') != 'reported' for i, id_ in enumerate(ids) if id_ not in rows)
            page.select_option('#rpPastPlaced', 'reported')
            assert page.locator('#rpPastBox .hp-tk:not([hidden])').count() == 12
            if enhanced:
                page.wait_for_function("document.querySelectorAll('#rpxPastGrid .rpx-cell:not([hidden])').length === 12")
            page.locator('#rpPastBar [data-result=won]').click()
            assert page.locator('#rpPastBox .hp-tk:not([hidden])').count() == 5
            page.locator('#rpPastBar [data-result=lost]').click()
            assert page.locator('#rpPastBox .hp-tk:not([hidden])').count() == 7
            if os.environ.get('SCREENSHOTS') and not with_overlay:
                page.screenshot(path=str(Path(os.environ['SCREENSHOTS']) / ('enhanced.png' if enhanced else 'fallback.png')))
            print(('Enhanced' if enhanced else 'Fallback') + f' browser: {len(ids)} entries, 14 selection records OK')
            page.close()
        browser.close()
    server.shutdown()

if __name__ == '__main__':
    main()
