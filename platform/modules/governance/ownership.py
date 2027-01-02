"""Institution-scoped identity evidence, matching and reversible assignments."""
from collections import defaultdict
from datetime import date
import json
import re
import unicodedata
from typing import Literal
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from . import documents

KEYS=('names','sexes','births','codes')
FIELDS=('name','sex','born','code')


def migrate(c):
    c.execute("""CREATE TABLE identity_matches(material INTEGER PRIMARY KEY,status TEXT,reason TEXT,
        candidates TEXT DEFAULT '[]',supplement TEXT DEFAULT '{}',paused INTEGER DEFAULT 0)""")
    c.execute("""CREATE TABLE identity_history(material INTEGER,actor TEXT,action TEXT,
        previous INTEGER,target INTEGER,note TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP)""")
    c.execute("CREATE INDEX identity_log ON identity_history(material)")


def clean(value):
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',str(value or ''))).upper()


def birth(value):
    v=re.sub('[年月./]','-',clean(value).rstrip('日').split('T')[0])
    try:
        d=date.fromisoformat(v) if '-' not in v else date(*map(int,v.split('-')))
        if date(1850,1,1)<=d<=date.today():return d.isoformat()
    except (TypeError,ValueError,OverflowError):
        pass
    return ''


def evidence(raw,text):
    meta=raw['meta']
    doc=raw.get('document')
    if doc:
        text=documents.projection(doc)[0]
        content=doc['content']
        kind=doc['file_type']
        if kind in ('csv','xlsx','docx'):
            tables=[content] if kind=='csv' else content.values() if kind=='xlsx' else content['tables']
            structured=[]
            for rows in tables:
                if not rows:continue
                header=[clean(v) for v in rows[0]]
                if '姓名' not in header or not {'性别','出生日期','院内编号'}.intersection(header):continue
                for row in rows[1:]:
                    structured.extend(f'{k}：{v}' for k,v in zip(header,row) if k and v)
            if structured:
                text='\n'.join((content['paragraphs'] if kind=='docx' else [])+structured)
        if kind=='json':
            text=re.sub(r'["{}]', '',text)
    text=unicodedata.normalize('NFKC',text)
    def values(label,pattern):
        return re.findall(r'(?:'+label+r')[ \t]*:?[ \t]*('+pattern+r')',text,re.I)
    names=values(r'姓\s*名',r'[\u4e00-\u9fff·]{2,12}?(?=\s|性别|[,;]|$)')
    sexes=values('性别',r'男|女|[MF]\b')
    dates=values('出生日期|出生年月日|生日',r'\d{4}(?:[-./年]\d{1,2}[-./月]\d{1,2}日?|\d{4})')
    codes=values('院内编号|患者编号|患者ID',r'[A-Za-z0-9_-]+')
    names.append(meta.get('index_name'))
    sexes.append(meta.get('sex'))
    dates.append(str(meta.get('born') or '').split(' ')[0])
    codes.append(meta.get('code'))
    refs=set()
    for label,key in [('检查号|检查编号|流水号','accession'),('就诊编号|就诊号','encounter'),
                      ('病理号','pathology'),('标本号','specimen')]:
        for v in values(label,r'[A-Za-z0-9_-]{4,80}')+[meta.get(key)]:
            if v and clean(v) not in ('NONE','NULL','UNKNOWN','0000','N/A','-'):
                refs.add('|'.join([clean(meta.get('system')),clean(meta.get('issuer')),key,clean(v)]))
    def accession(number):
        if number:refs.add('|'.join([clean(meta.get('system')),clean(meta.get('issuer')),'accession',clean(number)]))
    for number in re.findall(r'(?:门诊|住院|急诊)[ \t]+([0-9]{10,18})\b',text):
        accession(number)
    if doc and doc['file_type']=='dcm':
        def tag(k):
            return (doc['content'].get(k,{}).get('Value') or [''])[0]
        accession(tag('00080050'))
        pn=tag('00100010')
        if isinstance(pn,dict):names.append(pn.get('Ideographic') or pn.get('Alphabetic'))
        sexes.append(tag('00100040'))
        dates.append(tag('00100030'))
        if not meta.get('verified_dicom_id'):
            issuer=tag('00100021') or meta.get('issuer')
            if issuer and tag('00100020'):
                refs.add('|'.join(['DICOM',clean(issuer),'patient',clean(tag('00100020'))]))
            else:codes.append(tag('00100020'))
    sexmap={'男':'男','女':'女','M':'男','F':'女'}
    return dict(names=sorted({clean(n) for n in names if re.fullmatch('[\u4e00-\u9fff·]{2,40}',clean(n))
                              and clean(n) not in ('无名氏','未知','匿名','姓名','性别','出生日期','院内编号')}),
                sexes=sorted({sexmap[clean(v)] for v in sexes if clean(v) in sexmap}),
                births=sorted({birth(v) for v in dates if birth(v)}),
                codes=sorted({clean(v) for v in codes if v and clean(v) not in ('UNKNOWN','NONE','NULL','-')}),
                refs=sorted(refs),ocr=bool(doc and (doc['file_type'] in ('png','jpeg','jpg') or
                    (doc['file_type']=='pdf' and any('ocr' in x for x in doc['content']['pages']))))
                    and not (meta.get('index_name') and meta.get('sex') and meta.get('born')))


def merged(parsed,supplement):
    e=dict(parsed.get('identity',{}))
    for k,f in zip(KEYS,FIELDS):
        e[k]=sorted(set(e.get(k,[])) | ({clean(supplement[f])} if supplement.get(f) else set()))
    return e


def conflicts(e,p):
    for k,f in zip(KEYS,FIELDS):
        actual=clean(p.get(f))
        if len(e.get(k,[]))>1 or (actual and actual!='未知' and any(clean(v)!=actual for v in e.get(k,[]))):
            return True
    return False


def verify(c,key,parsed,p):
    row=c.execute('SELECT supplement FROM identity_matches WHERE material=?',(key,)).fetchone()
    if conflicts(merged(parsed,json.loads(row[0]) if row else {}),p):
        raise HTTPException(409,'身份信息冲突，请核对姓名、性别、出生日期和编号')


def mark(c,key,status,reason,ids=()):
    c.execute("""INSERT INTO identity_matches(material,status,reason,candidates) VALUES(?,?,?,?)
        ON CONFLICT(material) DO UPDATE SET status=excluded.status,reason=excluded.reason,
        candidates=excluded.candidates""",(key,status,reason,json.dumps(sorted(ids))))


def assign(c,core,s,r,p,action,note):
    from .intake import event
    from .extract import mask
    key=r['material']
    parsed=json.loads(r['parsed'])
    if p:
        verify(c,key,parsed,p)
        if '分类待确认' in parsed['flags']:raise HTTPException(409,'请先确认分类')
        parsed['flags']=[v for v in parsed['flags'] if v not in ('身份冲突','姓名与患者不符','编号变更')]
        parsed['masked']='\n'.join(mask(t,p) for t in parsed['text'].splitlines())
    pid=p.get('id')
    c.execute('UPDATE materials SET patient_id=? WHERE id=?',(pid,key))
    c.execute("""UPDATE reviews SET state=?,person=?,parsed=?,version=version+1 WHERE id=?""",
              ('待复核' if p else '待关联',json.dumps(p),json.dumps(parsed),r['id']))
    mark(c,key,'已关联' if pid else '暂缓',action+' · '+note)
    c.execute('UPDATE identity_matches SET paused=? WHERE material=?',(int(not pid),key))
    c.execute("""INSERT INTO identity_history(material,actor,action,previous,target,note)
        VALUES(?,?,?,?,?,?)""",(key,s['actor'],action,r['patient_id'],pid,note))
    event(c,core,s,key,action,note)
    handoff=core.providers.get('relations.request.v1')
    if handoff:handoff(c,s,{r['patient_id'],pid})


def reconcile(c,core,s,batch=None):
    """Caller holds BEGIN IMMEDIATE. Index contradictory evidence before creating patients."""
    # A concurrent manual recheck must not create a patient from half a batch.
    if c.execute("""SELECT 1 FROM reviews WHERE org=? AND state IN ('排队中','解析中') LIMIT 1""",
                 (s['org'],)).fetchone():return
    rows=c.execute("""SELECT r.id,r.material,r.parsed,r.state,m.patient_id,x.supplement,x.paused,
        EXISTS(SELECT 1 FROM review_history WHERE review=r.id) locked
        FROM reviews r JOIN materials m ON m.id=r.material AND m.org=r.org
        LEFT JOIN identity_matches x ON x.material=m.id
        WHERE r.org=? AND m.actor=? AND r.disposition='' AND r.parsed IS NOT NULL
        AND r.state IN ('待关联','待复核','已发布') AND r.digest=m.digest
        AND NOT EXISTS(SELECT 1 FROM material_holds WHERE material=m.id)
        AND (? IS NULL OR EXISTS(SELECT 1 FROM batch_lines WHERE material=m.id AND batch=?)) ORDER BY m.id""",
        (s['org'],s['actor'],batch,batch)).fetchall()
    if not rows:return
    people={}
    index=defaultdict(set)
    def add(p):
        people[p['id']]=p
        for f in ('name','code','born'):
            if p[f]:index[f,clean(p[f])].add(p['id'])
    for p in core.providers['patient.roster.v1'](c,s):add(p)
    pending=[]
    claims=defaultdict(set)
    anchors=defaultdict(set)
    codes=defaultdict(set)
    triples=defaultdict(set)
    for r in rows:
        parsed=json.loads(r['parsed'])
        if r['paused']:continue
        if '分类待确认' in parsed['flags']:
            if not r['locked']:mark(c,r['material'],'待关联','请先确认资料分类')
            continue
        e=merged(parsed,json.loads(r['supplement'] or '{}'))
        key=r['material']
        pid=r['patient_id']
        if pid:
            if pid in people and not conflicts(e,people[pid]) and not set(parsed['flags']) & {'归属隔离','编号变更','登记号冲突','姓名与患者不符'}:
                for ref in e.get('refs',[]):
                    anchors[ref].add(pid)
                    claims[ref].add(clean(people[pid]['code']))
                if not r['locked']:
                    c.execute("UPDATE identity_matches SET status='已关联',reason='患者信息已核实',candidates='[]' WHERE material=? AND status IN ('冲突','待关联')",(key,))
                    c.execute("INSERT OR IGNORE INTO identity_matches(material,status,reason) VALUES(?,'已关联','导入时指定患者')",(key,))
            elif not r['locked']:mark(c,key,'冲突','原件与当前患者信息不一致',[pid])
            continue
        if r['locked']:continue
        if any(len(e[k])>1 for k in KEYS) or set(parsed['flags']) & {'归属隔离','编号变更','登记号冲突','姓名与患者不符'}:
            mark(c,key,'冲突','原件或索引包含矛盾身份')
            continue
        name,sex,born,code=[next(iter(e[k]),'') for k in KEYS]
        triple=(name,sex,born)
        if code:
            for ref in e.get('refs',[]):claims[ref].add(code)
        if all(triple) and code:
            codes[triple].add(code)
            triples[code].add(triple)
        pending.append((r,e,triple,code))
    partial=[]
    for r,e,triple,code in sorted(pending,key=lambda x:not bool(x[3])):
        key=r['material']
        name,sex,born=triple
        ids=index['name',name] | index['code',code]
        exact={i for i in ids if tuple(clean(people[i][f]) for f in FIELDS[:3])==triple}
        if any(len(claims[ref])>1 for ref in e.get('refs',[])):
            mark(c,key,'冲突','业务号被多个患者使用',ids|set().union(*(index['code',v] for ref in e['refs'] for v in claims[ref])))
            continue
        if not all(triple) or e.get('ocr'):
            partial.append((r,e,ids))
            continue
        known=bool(code and exact and index['code',code]==exact)
        distinct=bool(code and not index['code',code] and all(
            people[i]['born'] and people[i]['born']!=born and people[i]['code']!=people[i]['patient_no']
            for i in ids))
        if (len(exact)>1 or (not known and (len(codes[triple])>1 or len(triples[code])>1))
                or (ids and not exact and not distinct)
                or (exact and (conflicts(e,people[next(iter(exact))]) or index['code',code]-exact))):
            mark(c,key,'冲突','同名、同号或三项匹配存在歧义',ids)
            continue
        if exact:
            p=people[next(iter(exact))]
            action='自动关联'
        else:
            if code and not re.fullmatch('[A-Z0-9_-]{1,40}',code):
                mark(c,key,'冲突','编号格式需核对')
                continue
            pid=core.providers['patient.create_internal.v1'](c,s,name,sex,born,code)
            p=core.providers['patient.identity.v1'](c,s,pid)
            add(p)
            action='自动建档'
        assign(c,core,s,r,p,action,'姓名、性别、出生日期一致')
        for ref in e.get('refs',[]):anchors[ref].add(p['id'])
    for r,e,ids in partial:
        key=r['material']
        for name in e['names']:ids=ids|index['name',name]
        for code in e['codes']:ids=ids|index['code',code]
        found=set().union(*(anchors[k] for k in e.get('refs',[])))
        for ref in e.get('refs',[]):
            for v in claims[ref]:
                found.update(i for i in index['code',v] if v not in triples or len(triples[v])==1)
        if len(found)>1 or any(conflicts(e,people[i]) for i in found):
            mark(c,key,'冲突','业务线索存在歧义',ids|found)
        elif found:
            mark(c,key,'待核实','业务号可追溯，请确认归属',found)
        elif any(claims[ref] for ref in e.get('refs',[]) if not e['codes']):
            mark(c,key,'待核实','已找到同业务号资料，来源身份尚待核实',ids)
        elif ids and all(conflicts(e,people[i]) for i in ids):
            mark(c,key,'冲突','已有患者信息不符',ids)
        else:
            mark(c,key,'待关联','识别结果待核实' if e.get('ocr') else '缺少完整身份信息',ids)

class Item(BaseModel):
    material:int
    version:int


class Decision(BaseModel):
    items:list[Item]=Field(min_length=1,max_length=100)
    action:Literal['确认归属','改绑','解绑','撤销','暂缓','恢复','补充信息']
    patient:int=0
    revision:int=0
    note:str=Field(min_length=1,max_length=500)
    name:str=Field(default='',max_length=40)
    sex:Literal['','男','女']=''
    born:date|None=None


def attach(router,core):
    def run(c,s,batch=None):
        reconcile(c,core,s,batch)
    core.providers['identity.reconcile.v1']=run
    access=Depends(core.access)

    @router.get('/identity')
    def queue(status:Literal['','待关联','待核实','冲突','暂缓','已关联']='',batch:int|None=None,
              after:int=0,s=access):
        with core.connect() as c:
            rows=c.execute("""SELECT m.id,m.file_no,m.filename,m.patient_id,p.patient_no,
                    json_extract(m.evidence,'$.batch') batch,r.version,r.state,
                    coalesce(x.status,CASE WHEN m.patient_id IS NULL THEN '待关联' ELSE '已关联' END) match_status,
                    x.reason,json_array_length(x.candidates) candidate_count
                FROM materials m JOIN reviews r ON r.material=m.id AND r.org=m.org
                LEFT JOIN identity_matches x ON x.material=m.id
                LEFT JOIN patients p ON p.id=m.patient_id AND p.org=m.org
                WHERE m.org=? AND (m.actor=? OR ?) AND m.id>? AND r.parsed IS NOT NULL
                  AND r.disposition='' AND (? IS NULL OR coalesce(json_extract(m.evidence,'$.batch'),0)=?)
                  AND (?='' OR match_status=?) AND NOT EXISTS(SELECT 1 FROM material_holds WHERE material=m.id)
                ORDER BY m.id LIMIT 101""",(s['org'],s['actor'],s['review'],after,batch,batch,status,status)).fetchall()
            core.audit(c,s,'identity.queue')
            return dict(items=[dict(r) for r in rows[:100]],more=len(rows)>100)

    @router.get('/identity/{key}')
    def detail(key:int,s=access):
        with core.connect() as c:
            r=c.execute("""SELECT m.file_no,m.patient_id,r.version,r.state,r.disposition,
                x.status,x.reason,x.candidates,x.supplement,json_extract(r.parsed,'$.identity') evidence,
                EXISTS(SELECT 1 FROM review_history WHERE review=r.id) locked
                FROM materials m JOIN reviews r ON r.material=m.id AND r.org=m.org
                LEFT JOIN identity_matches x ON x.material=m.id
                WHERE m.id=? AND m.org=? AND (m.actor=? OR ?) AND r.parsed IS NOT NULL
                AND NOT EXISTS(SELECT 1 FROM material_holds WHERE material=m.id)""",
                (key,s['org'],s['actor'],s['review'])).fetchone()
            if not r:raise HTTPException(404,'未找到可查看的资料')
            item=dict(r)
            item['history']=[dict(v) for v in c.execute(
                'SELECT * FROM identity_history WHERE material=? ORDER BY rowid DESC',(key,))]
            item['candidates']=[dict(v) for v in c.execute("""SELECT id,patient_no,code,name,sex,born,version
                FROM patients WHERE org=? AND id IN (SELECT value FROM json_each(?)) ORDER BY id""",
                (s['org'],r['candidates'] or '[]'))]
            for k in ('supplement','evidence'):item[k]=json.loads(item[k] or '{}')
            item['related']=[]
            refs=item['evidence'].get('refs',[])
            if refs:
                item['related']=[dict(v) for v in c.execute("""SELECT DISTINCT m.id,m.file_no,m.filename,
                    m.patient_id,j.value reference FROM materials m JOIN reviews r
                    ON r.material=m.id AND r.org=m.org JOIN json_each(r.parsed,'$.identity.refs') j
                    WHERE m.org=? AND m.actor=(SELECT actor FROM materials WHERE id=?) AND m.id!=?
                    AND r.disposition='' AND j.value IN (SELECT value FROM json_each(?))
                    AND NOT EXISTS(SELECT 1 FROM material_holds WHERE material=m.id)
                    ORDER BY m.id""",(s['org'],key,key,json.dumps(refs)))]
            core.audit(c,s,'identity.detail',key)
            return item

    @router.post('/identity/recheck')
    def check(batch:int|None=None,s=access):
        if not s['write']:raise HTTPException(403,'无操作权限')
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            rows=c.execute("""SELECT r.id,r.parsed,d.document,m.evidence FROM reviews r
                JOIN materials m ON m.id=r.material AND m.org=r.org
                JOIN source_documents d ON d.material=m.id AND d.revision=r.document_revision
                WHERE r.org=? AND m.actor=? AND r.state IN ('待关联','待复核') AND r.disposition=''
                AND (? IS NULL OR EXISTS(SELECT 1 FROM batch_lines WHERE material=m.id AND batch=?))
                AND NOT EXISTS(SELECT 1 FROM review_history WHERE review=r.id)""",
                (s['org'],s['actor'],batch,batch)).fetchall()
            for row in rows:
                parsed=json.loads(row['parsed'])
                identity=evidence(dict(meta=json.loads(row['evidence']),document=json.loads(row['document'])),parsed['text'])
                if parsed.get('identity')!=identity:
                    parsed['identity']=identity
                    c.execute('UPDATE reviews SET parsed=?,version=version+1 WHERE id=?',(json.dumps(parsed),row['id']))
            run(c,s,batch)
            core.audit(c,s,'identity.recheck')
        return {'ok':True}

    @router.post('/identity/decision')
    def decide(body:Decision,s=access):
        from .intake import event
        if not s['write']:raise HTTPException(403,'无操作权限')
        action=body.action
        note=body.note.strip()
        if not note:raise HTTPException(422,'请填写处理依据')
        if action=='补充信息' and len(body.items)!=1:raise HTTPException(422,'请逐份补充')
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            for item in body.items:
                key=item.material
                r=c.execute("""SELECT r.*,m.patient_id,x.paused FROM materials m JOIN reviews r
                    ON r.material=m.id AND r.org=m.org LEFT JOIN identity_matches x ON x.material=m.id
                    WHERE m.id=? AND m.org=? AND m.actor=? AND r.digest=m.digest
                    AND NOT EXISTS(SELECT 1 FROM material_holds WHERE material=m.id)""",
                    (key,s['org'],s['actor'])).fetchone()
                if not r:raise HTTPException(404,'找不到可操作的资料')
                if r['version']!=item.version or r['disposition'] or r['state'] not in ('待关联','待复核') or c.execute(
                        'SELECT 1 FROM review_history WHERE review=?',(r['id'],)).fetchone():
                    raise HTTPException(409,'资料已更新、隔离或进入复核')
                old=r['patient_id']
                if action in ('暂缓','恢复','补充信息'):
                    if old or (action=='恢复')!=bool(r['paused']):raise HTTPException(409,'归属状态已变化')
                    mark(c,key,'暂缓' if action=='暂缓' else '待关联',note)
                    if action=='补充信息':
                        data=dict(name=clean(body.name),sex=body.sex,born=birth(body.born))
                        if not any(data.values()) or (body.born and not data['born']):
                            raise HTTPException(422,'请核对补充信息')
                        if data['name'] and not re.fullmatch('[一-鿿·]{2,40}',data['name']):
                            raise HTTPException(422,'请核对姓名')
                        c.execute('UPDATE identity_matches SET supplement=json_patch(supplement,?) WHERE material=?',
                                  (json.dumps({k:v for k,v in data.items() if v}),key))
                    c.execute('UPDATE identity_matches SET paused=? WHERE material=?',(int(action=='暂缓'),key))
                    c.execute('UPDATE reviews SET version=version+1 WHERE id=?',(r['id'],))
                    event(c,core,s,key,action,note)
                    continue
                if r['paused'] and action!='撤销':raise HTTPException(409,'请先恢复关联')
                target=body.patient if action!='解绑' else None
                if action=='撤销':
                    last=c.execute('SELECT * FROM identity_history WHERE material=? ORDER BY rowid DESC LIMIT 1',(key,)).fetchone()
                    if not last or last['target']!=old or last['action']=='撤销':raise HTTPException(409,'没有可撤销的归属操作')
                    target=last['previous']
                elif bool(old)!=(action!='确认归属') or (action!='解绑' and not target) or old==target:
                    raise HTTPException(409,'归属状态不符')
                p=core.providers['patient.identity.v1'](c,s,target) if target else {}
                if target and (body.patient!=target or body.revision!=p['version']):raise HTTPException(409,'请核对目标患者版本')
                assign(c,core,s,r,p,action,note)
            run(c,s)
        return {'ok':True}
