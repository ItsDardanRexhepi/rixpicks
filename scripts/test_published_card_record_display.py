"""Archived selection results contribute to Overall, never to visible cards."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent
SIGNAL = 'Synthetic archived selection must not appear'

def row(key, verdict):
    return {'id':'rix-card-v1-'+key*64,'title':SIGNAL,'result':verdict,
            'selection_only':True,'placement':'not_placed'}

class TestRecordDisplay(unittest.TestCase):
    def run_fixture(self, rows):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            shutil.copy(HERE.parent/'history.json',root/'history.json')
            if rows is not None:
                (root/'published_card_results.json').write_text(json.dumps({'schema_version':1,'entries':rows}))
            run=subprocess.run([sys.executable,str(HERE/'build_history.py'),'history.json'],cwd=root,capture_output=True,text=True)
            return run.returncode, {f.name:f.read_text() for f in root.glob('*.html')}

    def test_counts_only_wins_and_losses_and_keeps_existing_history(self):
        self.assertEqual(self.run_fixture(None)[0],0)
        rc, pages=self.run_fixture([row('a','won'),row('b','lost'),row('c','pending'),row('d','void')])
        self.assertEqual(rc,0)
        original=json.loads((HERE.parent/'history.json').read_text())['days']
        w,l=(sum(int(d['record'].split('-')[i]) for d in original)+1 for i in [0,1])
        self.assertIn(f'id="rpOverall">{w}-{l}',pages['record.html'])
        self.assertTrue(all(SIGNAL not in s for s in pages.values()))
        self.assertEqual(pages['yesterday.html'],self.run_fixture(None)[1]['yesterday.html'])

    def test_duplicate_refuses_instead_of_double_count(self):
        self.assertNotEqual(self.run_fixture([row('a','won'),row('a','lost')])[0],0)

if __name__=='__main__': unittest.main()
