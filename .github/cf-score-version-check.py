"""Ensure a version-only deployment changes just the reviewed entry module."""
from email import policy
from email.parser import BytesParser
import hashlib
import json
import os
from pathlib import Path
import sys
from urllib.request import Request, urlopen

account = os.environ['CLOUDFLARE_ACCOUNT_ID']
base = f'https://api.cloudflare.com/client/v4/accounts/{account}/workers/scripts/rixpicks-jobs'

def get(path):
    req = Request(base + path, headers={'Authorization': 'Bearer ' + os.environ['CLOUDFLARE_API_TOKEN']})
    return urlopen(req, timeout=30)

with get('/deployments') as response:
    result = json.load(response)['result']
    versions = result['deployments'][0]['versions']
    assert len(versions) == 1 and versions[0]['version_id'].startswith('48a43b0b')
    assert versions[0]['percentage'] == 100
with get('/content/v2') as response:
    typ = response.headers['Content-Type']
    assert typ.startswith('multipart/')
    msg = BytesParser(policy=policy.default).parsebytes(f'Content-Type: {typ}\r\n\r\n'.encode() + response.read())
digest = lambda b: hashlib.sha256(b).hexdigest()
live = {part.get_filename(): digest(part.get_payload(decode=True)) for part in msg.iter_parts() if part.get_filename()}
root = Path(sys.argv[1]); built = {p.relative_to(root).as_posix(): digest(p.read_bytes()) for p in root.rglob('*') if p.is_file() and p.name != 'README.md'}
assert live['entry.py'] == '85e009c864c41823f73cc79925ad83cce3406611b914858b3ee5c646ed1f5505'
assert built['entry.py'] == 'd8dcaa799bd70d1ab7faaf99c76e139ade28fcef0a7728cb498197ac0fb79a0c'
if live.keys() != built.keys() or {k for k in live.keys() & built.keys() if live[k] != built[k]} != {'entry.py'}:
    raise SystemExit('Candidate does not exactly match live module names and hashes except entry.py; no upload.')
print(f'Compared {len(live)} module hashes: only entry.py changes.')
