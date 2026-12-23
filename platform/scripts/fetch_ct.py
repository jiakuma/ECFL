"""Optional independent CT series from the public IDC TCGA-ESCA collection."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / '.runtime/idc'

def fetch(record):
    site, files = record
    target = DEST/site
    if target.exists():
        print('Already present', site)
        return
    with TemporaryDirectory(dir=DEST) as temp:
        folder = Path(temp)/site
        folder.mkdir()
        for obj, digest in files.items():
            url = 'https://storage.googleapis.com/idc-open-data/' + obj
            with urlopen(url, timeout=60) as r:
                data = r.read()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError('Unexpected CT object ' + obj)
            (folder/Path(obj).name).write_bytes(data)
        folder.rename(target)
        print(site, len(files))

if __name__ == '__main__':
    DEST.mkdir(parents=True,exist_ok=True)
    manifest = json.loads((ROOT.parent/'data/idc.json').read_text('utf8'))
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch,manifest.items()))
