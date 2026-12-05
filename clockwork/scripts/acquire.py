"""Fetch one named public input to an external cache after checking size and SHA-256."""
import argparse
from hashlib import sha256
from pathlib import Path
import json
import tempfile
from urllib.parse import unquote,urlsplit
from urllib.request import urlopen

archive=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('name', nargs='?',help='Filename from the download manifest')
parser.add_argument('cache', nargs='?',type=Path,help='External directory')
parser.add_argument('--list',action='store_true')
args=parser.parse_args()
items=json.loads((archive/'manifests/downloads.json').read_text())
items={unquote(Path(urlsplit(r['url']).path).name):r for r in items}
if args.list:
    print('\n'.join(sorted(items)))
    raise SystemExit
if args.name not in items or args.cache is None:
    parser.error('Specify a manifest filename and external cache directory')
cache=args.cache.resolve()
if cache==archive or archive in cache.parents:
    parser.error('Use an external cache')
r=items[args.name]
cache.mkdir(parents=True,exist_ok=True)
dest=cache/args.name
def verify(f):
    digest=sha256()
    size=0
    while block:=f.read(1024*1024):
        digest.update(block)
        size+=len(block)
    if size!=r['bytes'] or digest.hexdigest()!=r['sha256']:
        raise ValueError('File failed integrity check: '+args.name)
if dest.exists():
    with dest.open('rb') as f: verify(f)
else:
    with tempfile.NamedTemporaryFile(dir=cache,delete=False) as out:
        tmp=Path(out.name)
        try:
            with urlopen(r['url'],timeout=60) as src:
                while block:=src.read(1024*1024):
                    out.write(block)
            out.flush()
            with tmp.open('rb') as f: verify(f)
            tmp.replace(dest)
        finally:
            tmp.unlink(missing_ok=True)
print(dest)
