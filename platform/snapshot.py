"""Consistent SQLite snapshot and verified restore. Never overwrite an existing target."""
import argparse,hashlib,json,sqlite3,os
from pathlib import Path
from contextlib import closing

def checksum(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def inspect(c):
    if c.execute('pragma integrity_check').fetchone()[0]!='ok' or c.execute('pragma foreign_key_check').fetchone():
        raise ValueError('Database integrity failure')
    tables=[x[0] for x in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'")]
    counts={t:c.execute('select count(*) from "'+t.replace('"','""')+'"').fetchone()[0] for t in tables}
    if 'materials' in counts:
        for key,digest,raw in c.execute('select id,digest,original from materials'):
            if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError(f'File {key} mismatch')
    return counts

def copy(source,target,restoring=False):
    source,target=Path(source).resolve(),Path(target).resolve()
    if not source.is_file():raise FileNotFoundError(source)
    if restoring:
        meta=json.loads(Path(str(source)+'.json').read_text('utf8'))
        if checksum(source)!=meta['sha256']:raise ValueError('Archive digest mismatch')
    target.parent.mkdir(parents=True,exist_ok=True)
    if any(Path(str(target)+suffix).exists() for suffix in ('-wal','-shm','.json')):
        raise FileExistsError(target)
    with target.open('xb'):pass
    try:
        with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
            dst.execute('pragma journal_mode=delete')
            if dst.execute("SELECT 1 FROM sqlite_master WHERE name='sessions'").fetchone():
                dst.execute('delete from sessions')
                dst.commit()
                dst.execute('vacuum')
            counts=inspect(dst)
        if restoring and counts!=meta['rows']:raise ValueError('Restore count mismatch')
        if not restoring:
            Path(str(target)+'.json').write_text(json.dumps(dict(sha256=checksum(target),rows=counts),indent=2),'utf8')
        return counts
    except BaseException:
        target.unlink(missing_ok=True)
        raise

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['backup','restore'])
    p.add_argument('source')
    p.add_argument('target')
    a=p.parse_args()
    print(copy(a.source,a.target,a.mode=='restore'))
