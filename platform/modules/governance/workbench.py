"""Materialized, actor-scoped observations of existing ingestion and review work."""
import hashlib
import json
from collections import Counter
from fastapi import Depends, HTTPException


def schema(c):
    c.execute("""CREATE TABLE governance_tasks(
        id INTEGER PRIMARY KEY, org TEXT, actor TEXT, source TEXT, name TEXT,
        fingerprint TEXT, UNIQUE(org,actor,source))""")
    c.execute("""CREATE TABLE governance_issues(
        task INTEGER REFERENCES governance_tasks(id), subject TEXT, category TEXT,
        reason TEXT, first_seen TEXT DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(task,subject))""")
    c.execute("""CREATE TABLE governance_runs(
        id INTEGER PRIMARY KEY, task INTEGER REFERENCES governance_tasks(id),
        observed TEXT DEFAULT CURRENT_TIMESTAMP, states TEXT, problems INTEGER)""")
    c.execute("CREATE INDEX governance_history ON governance_runs(task,id)")


def versions(c):
    c.execute('''CREATE TABLE governance_versions(
        task INTEGER REFERENCES governance_tasks(id), version INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP,
        summary TEXT NOT NULL, PRIMARY KEY(task,version))''')


def record(c, session, task):
    scope = session['org'],session['actor'],task['source']
    problems = task['issues']
    fingerprint = hashlib.sha256(json.dumps(task,sort_keys=True).encode()).hexdigest()
    row = c.execute("SELECT id,fingerprint FROM governance_tasks WHERE org=? AND actor=? AND source=?",scope).fetchone()
    if not row:
        key = c.execute("INSERT INTO governance_tasks(org,actor,source,name) VALUES(?,?,?,?)",
                        (*scope,task['name'])).lastrowid
    else:
        key = row['id']
    if not row or row['fingerprint']!=fingerprint:
        c.execute("UPDATE governance_tasks SET fingerprint=?,name=? WHERE id=?",(fingerprint,task['name'],key))
        c.execute("DELETE FROM governance_issues WHERE task=? AND subject NOT IN (SELECT key FROM json_each(?))",
                  (key,json.dumps(problems)))
        c.executemany("""INSERT INTO governance_issues(task,subject,category,reason) VALUES(?,?,?,?)
            ON CONFLICT(task,subject) DO UPDATE SET category=excluded.category,reason=excluded.reason""",
            [(key,k,p['category'],p['reason']) for k,p in problems.items()])
        c.execute("INSERT INTO governance_runs(task,states,problems) VALUES(?,?,?)",
                  (key,json.dumps(task['states']),len(problems)))
    task['id']=key
    task['history'] = [dict(at=r['observed'],states=json.loads(r['states']),problems=r['problems'])
        for r in c.execute("SELECT * FROM governance_runs WHERE task=? ORDER BY id DESC LIMIT 20",(key,))]
    task['issues'] = list(problems.values())


def collect(c, core, session, context=None):
    org,actor,review = session['org'],session['actor'],session['review']
    tasks,by_material = {},{}
    def group(source,name):
        return tasks.setdefault(source,dict(source=source,name=name,items=[],states=Counter(),issues={}))
    def issue(task,key,category,reason,title):
        task['issues'][key]=dict(category=category,reason=reason,title=title,subject=key)
    patients={}
    rows = c.execute("""SELECT m.id,m.filename,m.actor,m.patient_id,r.parsed IS NOT NULL ready,r.version,coalesce(nullif(r.disposition,''),r.state,'待解析') state,r.id rid,
        coalesce((SELECT json_extract(value,'$.value') FROM json_each(r.fields)
            WHERE json_extract(value,'$.key')='报告类型' LIMIT 1),json_extract(m.evidence,'$.kind')) kind, json_extract(r.parsed,'$.flags') flags,
        coalesce(b.created,m.created) created,b.id batch,b.name, h.reason held FROM materials m
        LEFT JOIN reviews r ON r.org=m.org AND r.material=m.id
        LEFT JOIN material_holds h ON h.material=m.id
        LEFT JOIN batches b ON b.id=json_extract(m.evidence,'$.batch') AND b.org=m.org AND b.actor=m.actor
        WHERE m.org=? AND (m.actor=? OR ?) ORDER BY m.id""",(org,actor,review))
    for r in rows:
        task = group('batch:'+str(r['batch']),r['name']) if r['batch'] else group('files:'+r['actor'],'单独导入 · '+r['actor'])
        task.setdefault('created',r['created'])
        by_material[r['id']]=task
        if r['patient_id'] and not r['held']:
            patients.setdefault(task['source'],set()).add(r['patient_id'])
        state = r['state'] or ('待解析' if r['patient_id'] else '待关联')
        if r['held'] and state=='已发布':
            state='隔离'
        task['states'][state]+=1
        task['items'].append(dict(mid=r['id'],title=r['filename'],kind=r['kind'] or '其他资料',state=state,
                                  version=r['version'],review=r['rid'] if review and r['ready'] and r['patient_id'] and state not in ('已隔离','已排除') else None))
        if not review and (r['held'] or state in ('解析失败','已隔离')):
            issue(task,f"material:{r['id']}",'隔离数据',r['held'] or state,r['filename'])
        if review and state in ('待复核','解析失败','已退回','已撤回'):
            flags=json.loads(r['flags'] or '[]')
            if flags or state!='待复核':
                issue(task,f"review:{r['rid']}:{r['version']}",'资料复核','、'.join(flags) or state,r['filename'])
    for r in c.execute("""SELECT b.id,b.name,b.created,l.id line,l.issue,l.path FROM batch_lines l
        JOIN batches b ON b.id=l.batch WHERE b.org=? AND (b.actor=? OR ?) AND l.state='异常' ORDER BY l.id""",
        (org,actor,review)):
        task=group('batch:'+str(r['id']),r['name'])
        task.setdefault('created',r['created'])
        issue(task,f"line:{r['line']}",'导入异常' if review else '隔离数据',r['issue'],r['path'])
    data=None
    snapshot=core.providers.get('registry.snapshot.v2')
    if not review and snapshot:
        data=snapshot(c,session)
        catalog=data['catalog']
        labels={d['code']:d['label'] for d in data['spec']}
        by_review={a['id']:by_material[a['mid']] for a in catalog['rows']}
        for person in data['people']:
            for cell in person['rows']:
                if cell['problem'] and not cell['closed']:
                    key=f"field:{data['version']}:{cell['rid']}:{cell['revision']}:{cell['code']}:{cell['index']}"
                    issue(by_review[cell['rid']],key,'数据异常',cell['state'],person['code']+' · '+labels[cell['code']]+' · '+cell['title'])
            for event in person['events']:
                if event['issues'] and not (event['logs'] and event['logs'][0]['closed']):
                    first=(event['reports']+event['frames'])[0]
                    issue(by_material[first['material']],event['revision'],'关联异常','、'.join(event['issues']),
                          person['code']+' · '+event['domain'])
        for asset in catalog['rows']:
            reason = asset['linkProblem']
            if reason:
                issue(by_material[asset['mid']],f"asset:{asset['id']}:{asset['v']}",'关联异常',reason,
                      asset['code']+' · '+asset['title'])
        for p in catalog['pending']:
            issue(group('intake','来源隔离'),p['object'],'隔离数据',p['issue'],p['object'])
    c.execute('''DELETE FROM governance_issues WHERE task IN (
        SELECT id FROM governance_tasks WHERE org=? AND actor=?
        AND source NOT IN (SELECT value FROM json_each(?)))''',(org,actor,json.dumps(list(tasks))))
    c.execute('''UPDATE governance_tasks SET fingerprint=NULL WHERE org=? AND actor=?
        AND source NOT IN (SELECT value FROM json_each(?))''',(org,actor,json.dumps(list(tasks))))
    if context is not None:context['snapshot']=data
    for task in tasks.values():
        task['patients']=len(patients.get(task['source'],()))
        record(c,session,task)
    return list(reversed(tasks.values()))


def attach(app,core):
    core.migrate('governance_work',[schema,versions])

    def detail(task_id,s,save):
        from .task import build
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            context={}
            tasks=collect(c,core,s,context)
            task=next((t for t in tasks if t['id']==task_id),None)
            if not task:raise HTTPException(404,'任务不可用')
            result=build(c,s,task,context['snapshot'],save)
            core.audit(c,s,'governance.recheck' if save else 'governance.detail',task_id)
            return result

    @app.get('/api/v1/reviews/workbench/{task_id}')
    def task_detail(task_id:int,s=Depends(core.access)):
        return detail(task_id,s,False)

    @app.post('/api/v1/reviews/workbench/{task_id}/recheck')
    def recheck(task_id:int,s=Depends(core.access)):
        if s['review'] or not s['write']:raise HTTPException(403,'仅授权医生可重新核验')
        return detail(task_id,s,True)

    @app.get('/api/v1/reviews/workbench')
    def workbench(s=Depends(core.access)):
        if 'materials.source.v1' not in core.providers:
            raise HTTPException(503,'资料服务不可用')
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            tasks=collect(c,core,s)
            core.audit(c,s,'governance.view',len(tasks))
            return {'tasks':tasks}
