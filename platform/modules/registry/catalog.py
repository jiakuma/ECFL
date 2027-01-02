"""Derive evidence only from the current actor's live publications."""
import json,re
from collections import defaultdict
from fastapi import Depends,HTTPException
from .events import fingerprint,date_value
from .identity import register
from datetime import date

RULE='local-2'
def assets(sources,events):
    by_id={r['id']:r for r in sources}
    result=[]
    for e in events:
        for item in e['reports']+e['frames']:
            r=by_id[item['id']]
            m=r.get('origin',{})
            d=r['dicom']
            text=r.get('source_text') or next((f['value'] for f in r['fields'] if f['key']=='正文'),'')
            snippets=[]
            for line in re.split('[。；\n]',text.replace(' ','')):
                for token,mode in [('家族史','家族史'),('未见','否定'),('疑似','待定'),('既往','病史')]:
                    if token in line:
                        snippets.append([mode,line[:100]])
                        break
            result.append(dict(id=r['id'],v=r['version'],hash=r['digest'],mid=r['material'],
                event=e['id'],domain=e['domain'],title=r['title'],kind=r['kind'],format=r['filename'].split('.')[-1],
                image=r['media'],ready=item.get('readable',True),issues=e['issues'],pair=e['paired'],
                series=item.get('series'),order=item.get('order'),thickness=d.get('SliceThickness'),
                at=r['when'],seen=r['available'],signed=r['signed'],stage=r['stage'],acc=e['accession'],
                meta={k:v for k,v in m.items() if k not in ('transcript','number','issuer','type','digest')},
                asserted=r.get('course_assertion',False) or bool(m.get('sample') and m.get('label') and any(line.strip()==m['sample']+' '+m['label'] for line in text.splitlines())),
                fields=r['fields'],snippets=snippets,clearance='未核验 · 禁止外发'))
    return result

def assemble(c,s,people,version,cutoff=''):
    scope=(s['org'],s['actor'])
    logs=[dict(x) for x in c.execute('SELECT * FROM decisions WHERE org=? AND actor=? ORDER BY id DESC',scope)]
    if cutoff:logs=[x for x in logs if date_value(x['created']) and date_value(x['created'])<=date_value(cutoff)]
    latest={}
    for x in logs:
        if x['action'] not in ('暂缓','不同人'):latest.setdefault(x['subject'],x)
    denied={k.split(':')[2] for k,d in latest.items() if k.startswith('frame:') and d['action'] in ('否认','解除','改绑')}
    ids={p['id']:p for p in people}
    aliases=defaultdict(list)
    for a in c.execute('SELECT * FROM local_ids WHERE org=?',(s['org'],)):
        aliases[a['pid']].append(dict(a))
    groups={};rows=[];pending=[]
    for p in people:
        pid=p['id']
        group=latest.get('person:'+str(pid),{})
        groups[pid]=group['target'] if group.get('action')=='合并' and group['target'] in ids else pid
        if not aliases[pid]:aliases[pid].append(dict(system='院内',raw=p['code'],start='',end=''))
        for a in p.pop('inventory'):

            a.update(pid=pid,master=groups[pid],code=p['code'],name=p['name'],paths=[],options=[],labels=[],sites=[])
            rows.append(a)
    for x in c.execute("SELECT object,issue FROM intake WHERE org=? AND actor=? AND issue!='' AND issue!='撤回' AND version=(SELECT max(b.version) FROM intake b WHERE (b.org,b.actor,b.object)=(intake.org,intake.actor,intake.object))",scope):
        pending.append(dict(x, identity=x['issue'] in ('旧号有效期待核对','来源归属冲突','DICOM 患者冲突')))
    events=defaultdict(list);samples=defaultdict(list);pathology=set()
    for a in rows:
        m=a['meta']
        if a['domain']=='病理':
            pathology.add(a['master'])
            if m.get('sample'):samples[a['pid'],m.get('parent'),m['sample']].append(a)
        if a['kind']=='内镜':events[a['pid'],a['acc']].append(a)
    report_events={b['event'] for b in rows if not b['image']}
    for a in rows:
        a['eligible']=a['ready'] and not a['issues']
        m=a['meta'];pid=a['pid']
        a['same']=a['master'] in pathology
        a['report']=str(pid)+'/'+m.get('report',str(a['id']))
        if a['image'] and a['event'] not in report_events:a['pair']=False
        if a['kind']!='内镜关键帧':continue
        a['candidates']=[]
        a['examSubject']=f"exam:{pid}:{a['id']}:{a['v']}"
        if not a['pair'] and not a['acc'] and set(a['issues'])<=set(['缺少关联标识','影像缺少报告']):
            candidates=[d for (p,k),ds in events.items() if p==pid and k and len(ds)==1 for d in ds
                        if d['at'] and a['at'] and a['at'][:10]==d['at'][:10] and set(d['issues'])<=set(['报告缺少影像'])]
            a['candidates']=[dict(key=str(d['id'])+'/'+str(d['v']),name=d['title']+' · '+d['acc'],id=d['id']) for d in candidates]
            exam=latest.get(a['examSubject'],{})
            for d,opt in zip(candidates,a['candidates']):
                if exam.get('action')=='配对' and exam.get('target')==opt['key']:
                    a.update(acc=d['acc'],pair=True,linked=d['event'],issues=[],manual=True)
                    a['eligible']=True
                    d.update(pair=True,issues=[],eligible=True)
        docs=events[pid,a['acc']]
        doc=docs[0] if len(docs)==1 and docs[0]['event']==a.get('linked',a['event']) and a['pair'] else None
        a['subject']=f"frame:{pid}:{a['id']}:{a['v']}:"+str((doc['id'],doc['v']) if doc else '')
        decision=latest.get(a['subject'],{})
        a['action']=decision.get('action','')
        if not doc:
            a['gap']='缺少可靠检查配对'
            continue
        a['pairedReport']=doc['id']
        lesions=doc['meta'].get('lesions',{})
        a['options']=[dict(key=k,site=v) for k,v in lesions.items()]
        targets=m.get('targets',[m.get('target')])
        if a['action'] in ('解除','否认') or (not decision and str(a['id']) in denied):targets=[]
        if a['action'] in ('确认','改绑'):targets=[decision['target']]
        for l in targets:
            if l not in lesions:continue
            a['sites'].append(dict(key=l,site=lesions[l]))
            for (p,parent,tube),reports in samples.items():
                if not parent or (p,parent)!=(pid,a['acc']):continue
                if any(x['meta'].get('targets')!=[l] or x['issues'] for x in reports):continue
                for report in reports:
                    r=report['meta']
                    if not r.get('collection') or not r.get('label'):continue
                    # Only explicit specimen-specific assertions from the source, never free text matches.
                    if not report['asserted']:continue
                    a['paths'].append(dict(lesion=l,site=lesions[l],tube=tube,collection=r['collection'],
                        report=report['id'],event=report['event'],version=report['v'],label=r['label']))
        labels={x['label'] for x in a['paths']}
        if len(labels)==1:a['labels']=sorted(labels)
        a['gap']='' if a['labels'] else '病理结论冲突' if labels else '缺少独立标本或病理' if a['sites'] else '缺少病灶定位'
    inventory=dict(scope=scope,version=version,rule=RULE,cutoff=cutoff,groups={str(k):v for k,v in groups.items()},
        refs=[[a['pid'],a['id'],a['v'],a['hash'],a['event'],a['paths'],a['issues'],a.get('linked'),a['sites'],a['labels'],a['ready']] for a in rows],
        decisions=[x['id'] for x in logs])
    revision=fingerprint(inventory)
    history=[dict(dict(x),valid=x['revision']==revision) for x in c.execute(
        'SELECT id,created,revision FROM manifests WHERE org=? AND actor=? ORDER BY id DESC',scope)]
    for a in rows:
        a['linkProblem'] = a.get('gap') or ('混合取材' if len(a['meta'].get('targets') or [])>1 else
                            '病灶连续性未确认' if a['meta'].get('prior') else '')
    return dict(rows=rows,groups=groups,aliases=aliases,pending=pending,logs=logs,revision=revision,history=history,rule=RULE),inventory

def attach(app,core,snapshot):
    @app.get('/api/v1/registry/manifest/{key}')
    def manifest(key:int,s=Depends(core.access)):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute('SELECT revision,inventory FROM manifests WHERE id=? AND org=? AND actor=?',
                          (key,s['org'],s['actor'])).fetchone()
            if not row:raise HTTPException(404,'快照不存在')
            live=snapshot(c,s,internal=True)
            saved=json.loads(row['inventory'])
            if row['revision']!=live['catalog']['revision'] or fingerprint(saved)!=row['revision']:
                raise HTTPException(409,'来源、授权或规则已变更，快照失效')
            core.audit(c,s,'registry.manifest',key)
            return saved

    @app.post('/api/v1/registry/decision')
    def decide(body:dict,s=Depends(core.access)):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            data=snapshot(c,s,internal=True)
            cat=data['catalog']
            if body.get('revision')!=cat['revision']:raise HTTPException(409,'资料已更新，请刷新')
            subject=body.get('subject');act=body.get('action');target=body.get('target')
            note=str(body.get('note') or '').strip()
            scope=(s['org'],s['actor'])
            if act=='保存快照':
                c.execute('INSERT INTO manifests(org,actor,revision,inventory) VALUES(?,?,?,?)',(*scope,cat['revision'],json.dumps(data['inventory'])))
                core.audit(c,s,'registry.freeze',cat['revision'])
                return {'ok':True}
            if not isinstance(subject,str) or type(target) not in (int,str) or len(str(target))>180 or not isinstance(act,str):raise HTTPException(422,'无效对象')
            if not note or len(note)>400:raise HTTPException(422,'请填写核对依据，最多 400 字')
            groups=cat['groups']
            frame=next((a for a in cat['rows'] if a.get('subject')==subject and subject),None)
            exam=next((a for a in cat['rows'] if a.get('examSubject')==subject and subject),None)
            if exam:
                if act not in ('配对','解除','否认','暂缓') or (act=='配对' and target not in [o['key'] for o in exam['candidates']]):
                    raise HTTPException(422,'请核对本次检查候选')
                affected=[exam]
            elif frame:
                if act in ('确认','改绑') and target not in [o['key'] for o in frame['options']]:raise HTTPException(422,'请选择本次检查的病灶')
                if act not in ('确认','改绑','否认','解除','暂缓'):raise HTTPException(422,'操作无效')
                affected=[frame]
            else:
                pid=next((p for p in groups if subject=='person:'+str(p)),None)
                if not pid or act not in ('合并','拆分','不同人','暂缓','登记编号'):raise HTTPException(422,'无效身份操作')
                if act=='登记编号':
                    mapping=body.get('mapping')
                    if not isinstance(mapping,dict):raise HTTPException(422,'请填写来源映射')
                    d={k:str(mapping.get(k,'')).strip() for k in ['system','issuer','type','number','start','end']}
                    if not all(0<len(d[k])<=64 for k in ('system','issuer','type','number')):raise HTTPException(422,'请填写完整的来源编号')
                    try:
                        for value in [d['start'],d['end']]:
                            if value:date.fromisoformat(value)
                        register(c,s['org'],d,pid)
                    except ValueError:raise HTTPException(409,'时间区间无效或编号已绑定其他身份')
                    subject='alias:'+str(pid)
                    target=d['system']+' '+d['number']
                if act=='不同人' and (target not in groups or groups[pid]==groups[target]):raise HTTPException(422,'请先拆分已有关系')
                if act=='合并' and (target not in groups or target==pid or groups[target]!=target or
                    groups[pid]!=pid or list(groups.values()).count(pid)>1):raise HTTPException(422,'请先拆分已有关系')
                if act=='拆分' and groups[pid]==pid:raise HTTPException(422,'请选择并入的来源身份')
                if act=='拆分':target=groups[pid]
                affected=[a for a in cat['rows'] if a['pid'] in (pid,groups[pid],target)]
                uncertain=[]
                if act=='拆分':
                    confirmed=body.get('confirmed')
                    if not isinstance(confirmed,list):raise HTTPException(422,'请逐项核对拆分归属')
                    uncertain=[a['mid'] for a in affected if a['id'] not in confirmed]
                    if uncertain:core.providers['materials.hold.v1'](c,s,uncertain)
                if act in ('合并','拆分'):
                    for a in affected:
                        if a['mid'] in uncertain:
                            row=c.execute('SELECT parsed FROM reviews WHERE id=?',(a['id'],)).fetchone()
                            parsed=json.loads(row[0] or '{}')
                            parsed.setdefault('flags',[]).append('归属隔离')
                            c.execute("UPDATE reviews SET state='待复核',parsed=?,note=? WHERE id=?",(json.dumps(parsed),note,a['id']))
                        c.execute('UPDATE reviews SET version=version+1 WHERE id=?',(a['id'],))
                        c.execute("""INSERT INTO review_history(review,version,action,actor,note,fields,person,digest)
                            SELECT id,version,?,?,?,fields,person,digest FROM reviews WHERE id=?""",(act,s['actor'],note,a['id']))
            impact=dict(held=uncertain if act=='拆分' else [],assets=[x['id'] for x in affected],snapshots=[h['id'] for h in cat['history'] if h['valid']])
            c.execute('INSERT INTO decisions(org,actor,subject,action,target,note,impact) VALUES(?,?,?,?,?,?,?)',
                      (*scope,subject,act,target,note,json.dumps(impact)))
            core.audit(c,s,'registry.'+act,subject)
            return impact
