"""Hospital-local identifiers. Intervals are half open."""
import unicodedata
from datetime import date

def schema(c):
    c.execute("""CREATE TABLE local_ids(org,system,issuer,type,raw,number,start,end,pid INTEGER,
        UNIQUE(org,system,issuer,type,number,start,end,pid))""")
    c.execute("""CREATE TABLE intake(org,actor,object,version INTEGER,pid INTEGER,mid INTEGER,issue,source,
        received DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(org,actor,object,version))""")
    c.execute("""CREATE TABLE decisions(id INTEGER PRIMARY KEY,org,actor,subject,action,target,note,impact,
        created DEFAULT CURRENT_TIMESTAMP)""")
    c.execute("""CREATE TABLE manifests(id INTEGER PRIMARY KEY,org,actor,revision,inventory,created DEFAULT CURRENT_TIMESTAMP)""")

def norm(value):
    return unicodedata.normalize('NFKC',value).strip().upper()

def register(c,org,d,pid):
    key=(org,d['system'],d['issuer'],d['type'],norm(d['number']))
    lo,hi=d['start'],d['end']
    if not key[-1] or (hi and hi<=lo):raise ValueError('编号或时间无效')
    for a,b,p in c.execute('SELECT start,end,pid FROM local_ids WHERE (org,system,issuer,type,number)=(?,?,?,?,?)',key):
        if p!=pid and (not hi or a<hi) and (not b or lo<b):raise ValueError('编号有效期冲突')
    c.execute('INSERT OR IGNORE INTO local_ids VALUES(?,?,?,?,?,?,?,?,?)',(*key[:4],d['number'],key[-1],lo,hi,pid))

def resolve(c,org,d):
    day=d['when'][:10]
    if day:
        try:date.fromisoformat(day)
        except ValueError:return None
    ids={p for a,b,p in c.execute('SELECT start,end,pid FROM local_ids WHERE (org,system,issuer,type,number)=(?,?,?,?,?)',
        (org,d['system'],d['issuer'],d['type'],norm(d['number']))) if (not a and not b) or (day and a<=day and (not b or day<b))}
    return ids.pop() if len(ids)==1 else None
