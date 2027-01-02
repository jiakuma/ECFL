"""Persistent examination membership and source-aware content entities."""
from collections import defaultdict
from hashlib import sha256
import json
from fastapi import HTTPException

MODEL='examination-2'


def migrate(c):
    c.execute("ALTER TABLE relation_jobs ADD COLUMN model TEXT NOT NULL DEFAULT ''")
    c.execute("ALTER TABLE relation_objects ADD COLUMN sources TEXT NOT NULL DEFAULT '[]'")
    c.execute("""CREATE TABLE relation_examinations(
        id INTEGER PRIMARY KEY,job INTEGER NOT NULL REFERENCES relation_jobs(id),
        kind TEXT,identifier TEXT,issuer TEXT,day TEXT,study TEXT,
        UNIQUE(job,kind,identifier,issuer,day))""")
    c.execute("""CREATE TABLE relation_memberships(
        id INTEGER PRIMARY KEY,job INTEGER NOT NULL REFERENCES relation_jobs(id),
        examination INTEGER NOT NULL REFERENCES relation_examinations(id),material INTEGER NOT NULL,
        series TEXT DEFAULT '',decision TEXT DEFAULT '确认',evidence TEXT,version INTEGER DEFAULT 1,
        client_id TEXT,UNIQUE(job,examination,material))""")
    c.execute("""CREATE UNIQUE INDEX relation_member_confirmed ON relation_memberships(job,material)
        WHERE decision='确认'""")


def build(files, org):
    events={}
    members=[]
    assigned={}
    def kind(f):
        return 'CT' if f['kind'] in ('CT','CT 切片') else '内镜'
    def issuer(f):
        return f['scope'][1] or org
    def date(f):
        value=f['days'].get('检查')
        return value[0].isoformat() if value else ''
    def checks(f):
        return list(f['ids'].get('检查',{}))
    def event(f, identifier, day):
        key=(kind(f),identifier,issuer(f),day)
        if key not in events:
            events[key]=dict(key=key,kind=key[0],identifier=identifier,issuer=key[2],day=day,study='')
        return events[key]
    for f in files:
        if f['kind'] in ('内镜','CT') and len(checks(f))==1:
            event(f,checks(f)[0],date(f))
    for f in files:
        values=checks(f)
        matching=[e for e in events.values() if e['identifier'] in values and e['issuer']==issuer(f)
                  and (f['kind'] not in ('内镜','内镜关键帧','CT','CT 切片') or e['kind']==kind(f))]
        if not matching and f['kind'] in ('内镜关键帧','CT 切片') and (len(values)==1 or f.get('study')):
            matching=[event(f,values[0] if len(values)==1 else f['study'],date(f))]
        if len(matching)>1:
            exact=[e for e in matching if e['day']==date(f)]
            if len(exact)==1:matching=exact
        confirmed=len(matching)==1
        if confirmed:assigned[f['mid']]=matching[0]['key']
        for e in matching:
            if f.get('study') and confirmed and not e['study']:e['study']=f['study']
            series=(f.get('study','')+'|'+f['series']) if f.get('series') else ''
            members.append(dict(event=e['key'],material=f['mid'],series=series,
                decision='确认' if confirmed else '待核对',
                evidence=dict(identifiers={k:dict(v) for k,v in f['ids'].items()},
                              message='原始检查编号对应' if confirmed else '同号检查存在多个候选')))
    # Explicit application and collection identifiers can trace a report back to its examination.
    for _ in files:
        added=False
        for f in files:
            if f['mid'] in assigned or f['kind'] not in ('病理','补充报告','取材记录','病理申请单'):continue
            via=defaultdict(list)
            for other in files:
                if other['mid'] not in assigned or issuer(f)!=issuer(other):continue
                allowed=other['kind'] in ('取材记录','病理申请单') or f['kind']=='补充报告' and other['kind']=='病理'
                if not allowed:continue
                hits={name:sorted(set(f['ids'].get(name,{}))&set(other['ids'].get(name,{})))
                      for name in ('申请','取材','标本','病理')}
                valid=bool(hits['申请'] or hits['取材'] or f['kind']=='补充报告' and hits['病理']
                           or any(len(v)>=8 for v in hits['标本']))
                if valid:via[assigned[other['mid']]].append(dict(material=other['mid'],identifiers=hits))
            if not via:continue
            clear=len(via)==1 and not checks(f)
            if clear:assigned[f['mid']]=next(iter(via));added=True
            existing={m['event'] for m in members if m['material']==f['mid']}
            for key,proof in via.items():
                if key in existing:continue
                members.append(dict(event=key,material=f['mid'],series='',decision='确认' if clear else '待核对',
                    evidence=dict(message='通过申请或取材编号追溯检查',via=proof)))
        if not added:break
    # The explicit examination groups supply the business scope for local specimen labels.
    requests=defaultdict(set)
    for f in files:
        for o in f['objects'][1:]:
            if o['kind']=='标本' and f['mid'] in assigned:
                requests[assigned[f['mid']],o['label']].update(f['ids'].get('申请',{}))
    representatives={}
    for f in files:
        for o in f['objects']:
            o['material']=f['mid']
            source=dict(material=f['mid'],line=o['line'],text=o['text'],label=o['label'],mixed=bool(f['mixed']))
            key=('source',f['mid'],o['kind'],o['label'],o['line'])
            scope=assigned.get(f['mid'])
            if scope and o['kind'] in ('病灶','标本'):
                request=tuple(sorted(f['ids'].get('申请',{}))) if len(requests[scope,o['label']])>1 else ()
                if o['kind']=='标本' and len(requests[scope,o['label']])>1 and not request:
                    request=('unresolved',f['mid'])
                key=(o['kind'],scope,o['label'],request)
            if key not in representatives:
                o['sources']=[source];representatives[key]=o;o['canonical']=o
            else:
                target=representatives[key]
                if source not in target['sources']:target['sources'].append(source)
                o['canonical']=target
    return list(events.values()),members,assigned


def normalize(items, assigned):
    groups={}
    for x,y,kind,proof,issues,rank,auto in items:
        if kind in ('检查图片','检查影像','检查取材','检查送检','检查病理'):
            continue
        a,b=x.get('canonical',x),y.get('canonical',y)
        if a is b:continue
        same=assigned.get(x['material']) is not None and assigned.get(x['material'])==assigned.get(y['material'])
        if same:
            quality=[v for v in issues if v in ('编号来源不同','日期超出窗口','日期超出检索窗口')]
            if quality:proof=dict(proof,warnings=quality)
            issues=[v for v in issues if v not in quality]
        if x['kind']==y['kind']=='文件' and same and kind!='病理补充':
            continue
        key=(id(a),id(b),kind)
        if key not in groups:
            groups[key]=[a,b,kind,dict(proof),list(issues),rank,auto]
            groups[key][3]['sources']=[dict(proof)]
        else:
            row=groups[key]
            if proof not in row[3]['sources']:row[3]['sources'].append(dict(proof))
            row[4]=sorted(set(row[4]+issues))
            row[5]=max(row[5],rank)
            row[6]=row[6] and auto
    conclusions=defaultdict(set)
    for row in groups.values():
        if row[2]=='标本结果':conclusions[id(row[0])].add(row[1]['label'])
    for row in groups.values():
        if row[2]=='标本结果' and len(conclusions[id(row[0])])>1:
            row[4]=sorted(set(row[4]+['同一标本存在不同病理结论，需核对原文']))
            row[6]=False
    return [tuple(row) for row in groups.values()]


def persist(c,job,events,members):
    ids={}
    for e in events:
        ids[e['key']]=c.execute("""INSERT INTO relation_examinations(job,kind,identifier,issuer,day,study)
            VALUES(?,?,?,?,?,?)""",(job,e['kind'],e['identifier'],e['issuer'],e['day'],e['study'])).lastrowid
    for m in members:
        c.execute("""INSERT INTO relation_memberships(job,examination,material,series,decision,evidence)
            VALUES(?,?,?,?,?,?)""",(job,ids[m['event']],m['material'],m['series'],m['decision'],
            json.dumps(m['evidence'],ensure_ascii=False)))


def data(c,job):
    events=[dict(row) for row in c.execute('SELECT * FROM relation_examinations WHERE job=? ORDER BY day,id',(job,))]
    members=[dict(row) for row in c.execute("""SELECT * FROM relation_memberships
        WHERE job=? AND decision IN ('确认','待核对') ORDER BY id""",(job,))]
    groups={}
    for m in members:
        m['evidence']=json.loads(m['evidence'])
        if m['series'] and m['decision']=='确认':
            key=(m['examination'],m['series'])
            group=groups.setdefault(key,dict(id=sha256(str(key).encode()).hexdigest()[:16],
                examination=m['examination'],identifier=m['series'].split('|')[-1],materials=[]))
            group['materials'].append(m['material'])
    return dict(examinations=events,memberships=members,series=list(groups.values()))


def save_members(c,job,inputs,note):
    if inputs is None:return []
    known={r['client_id'] or 'm:'+str(r['id']):dict(r) for r in c.execute(
        "SELECT * FROM relation_memberships WHERE job=? AND decision IN ('确认','待核对')",(job,))}
    events={r[0] for r in c.execute('SELECT id FROM relation_examinations WHERE job=?',(job,))}
    materials={r[0] for r in c.execute("SELECT material FROM relation_objects WHERE job=? AND kind='文件'",(job,))}
    changes=[]
    seen=set()
    for item in inputs:
        if item.examination not in events or item.material not in materials:
            raise HTTPException(422,'检查与资料不属于当前患者任务')
        key=(item.examination,item.material)
        if key in seen:raise HTTPException(422,'检查归属重复')
        seen.add(key)
        old=known.get(item.id)
        if old and (old['examination'],old['material'])!=key:
            if not note:raise HTTPException(422,'请填写归属修改依据')
            c.execute("UPDATE relation_memberships SET decision='排除',version=version+1 WHERE id=?",(old['id'],))
            old=None
        desired='确认' if item.confirmed else '待核对'
        if not old or old['decision']!=desired:
            if not note:raise HTTPException(422,'请填写归属核对依据')
            other=c.execute("""SELECT id FROM relation_memberships WHERE job=? AND material=?
                AND decision='确认' AND examination!=?""",(job,item.material,item.examination)).fetchone()
            if other:raise HTTPException(409,'资料已有明确检查归属，请先核对原始检查编号')
            c.execute("""INSERT INTO relation_memberships(job,examination,material,decision,evidence,client_id)
                VALUES(?,?,?,?,?,?) ON CONFLICT(job,examination,material) DO UPDATE SET
                decision=excluded.decision,evidence=excluded.evidence,client_id=excluded.client_id,version=version+1""",
                (job,item.examination,item.material,desired,json.dumps(dict(message=note,manual=True),ensure_ascii=False),item.id))
            if item.confirmed:
                c.execute("""UPDATE relation_memberships SET decision='排除',version=version+1
                    WHERE job=? AND material=? AND examination!=? AND decision='待核对'""",
                    (job,item.material,item.examination))
            changes.append('核对检查归属 · '+str(item.material))
        known.pop(item.id,None)
    for row in known.values():
        if row['decision']=='确认' and row['version']==1 and not json.loads(row['evidence']).get('manual'):continue
        if not note:raise HTTPException(422,'请填写归属核对依据')
        c.execute("UPDATE relation_memberships SET decision='排除',version=version+1 WHERE id=?",(row['id'],))
        changes.append('排除检查归属 · '+str(row['material']))
    return changes
