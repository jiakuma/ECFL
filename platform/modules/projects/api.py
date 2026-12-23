from fastapi import Depends,HTTPException
from pydantic import BaseModel,Field
from backend.research import require,provider,digest
import secrets,json

class Plan(BaseModel):
    name:str=Field(min_length=1,max_length=60)
    purpose:str=Field(min_length=1,max_length=500)
    version:int=0

class Grant(BaseModel):
    enabled:bool
    epoch:int

class Note(BaseModel):
    text:str=Field(min_length=1,max_length=500)
    cohort:int
    dataset:int=0
    case:str
    version:int=0

def schema(c):
    c.execute("""CREATE TABLE research_projects(id INTEGER PRIMARY KEY,org TEXT,owner TEXT,salt TEXT,
               member INTEGER DEFAULT 0,epoch INTEGER DEFAULT 1,created TEXT DEFAULT CURRENT_TIMESTAMP)""")
    c.execute("""CREATE TABLE research_plans(project INTEGER,version INTEGER,name TEXT,purpose TEXT,
               created TEXT DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(project,version))""")
    c.execute("""CREATE TABLE research_notes(project INTEGER,cohort INTEGER,dataset INTEGER,subject TEXT,
               version INTEGER,body TEXT,actor TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP,
               PRIMARY KEY(project,cohort,dataset,subject,version))""")
    c.execute("CREATE TABLE research_scope(org TEXT,pid INTEGER,material INTEGER PRIMARY KEY,digest TEXT,code TEXT)")

def install(app,core):
    core.migrate('projects',[schema])
    def access(c,s,project,owner=False):
        p=c.execute('SELECT * FROM research_projects WHERE id=? AND org=?',(project,s['org'])).fetchone()
        require(p and (p['owner']==s['actor'] or (not owner and p['member'] and s['actor']=='yu')),'无本项目权限',403)
        s['research_owner']=p['owner']
        s['research_materials']={r['material']:(r['pid'],r['digest']) for r in c.execute(
            'SELECT material,pid,digest FROM research_scope WHERE org=?',(s['org'],))}
        version=c.execute('SELECT max(version) FROM research_plans WHERE project=?',(project,)).fetchone()[0]
        return dict(p,plan=version)
    core.providers['projects.access.v1']=access

    def sources(c,s,p,check=None):
        scope={x['material']:x for x in c.execute('SELECT * FROM research_scope WHERE org=?',(s['org'],))}
        require(scope,'本机构未配置仿真研究范围',403)
        live={}
        for patient in provider(core,'patient.roster.v1')(c,s):
            pid=patient['id']
            approved=[x for x in scope.values() if x['pid']==pid and x['code']==patient['code']]
            if not approved:continue
            docs=provider(core,'governance.events.v1')(c,s,pid,include_digest=True)
            docs=[r for r in docs if r['material'] in scope and scope[r['material']]['pid']==pid and
                  scope[r['material']]['code']==patient['code'] and scope[r['material']]['digest']==r['digest']]
            alias=digest([p['salt'],pid])[:12].upper()
            live[alias]=(pid,docs)
        if check is not None:
            for alias,refs in check.items():
                require(alias in live,'研究范围已改变',409)
                valid={(r['id'],r['version']) for r in live[alias][1]}
                require(all(tuple(x) in valid for x in refs),'来源已撤回、修订或移出授权范围，请建立新版本',409)
        return live
    core.providers['projects.sources.v1']=sources

    @app.get('/api/v1/research/projects')
    def projects(s=Depends(core.access)):
        with core.connect() as c:
            rows=c.execute("""SELECT id,owner,member,epoch FROM research_projects WHERE org=? AND
                 (owner=? OR (member=1 AND ?='yu')) ORDER BY id DESC""",(s['org'],s['actor'],s['actor'])).fetchall()
            return [dict(**r,plans=[dict(x) for x in c.execute('SELECT * FROM research_plans WHERE project=? ORDER BY version DESC',(r['id'],))]) for r in rows]

    @app.post('/api/v1/research/projects')
    def plan(body:Plan,project:int=0,s=Depends(core.access)):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            require(s['actor']=='chen' and c.execute('SELECT 1 FROM research_scope WHERE org=?',(s['org'],)).fetchone(),'仅仿真机构项目负责人可操作',403)
            require(body.name.strip() and body.purpose.strip(),'请填写项目名称及研究方案')
            if project:
                access(c,s,project,True)
                # A changed protocol needs a fresh approval and separate snapshots.
                require(not c.execute('SELECT 1 FROM research_plans WHERE project=? AND version>?',(project,body.version)).fetchone(),'方案已更新',409)
                c.execute('UPDATE research_projects SET epoch=epoch+1,member=0 WHERE id=?',(project,))
            else:
                project=c.execute('INSERT INTO research_projects(org,owner,salt) VALUES(?,?,?)',(s['org'],s['actor'],secrets.token_hex(16))).lastrowid
            latest=c.execute('SELECT coalesce(max(version),0) FROM research_plans WHERE project=?',(project,)).fetchone()[0]
            require(body.version==latest,'方案已更新',409)
            c.execute('INSERT INTO research_plans(project,version,name,purpose) VALUES(?,?,?,?)',(project,latest+1,body.name.strip(),body.purpose.strip()))
            core.audit(c,s,'project.plan',project)
            return dict(id=project)

    @app.post('/api/v1/research/projects/{project}/member')
    def grant(project:int,body:Grant,s=Depends(core.access)):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            p=access(c,s,project,True)
            require(p['epoch']==body.epoch,'授权已更新',409)
            c.execute('UPDATE research_projects SET member=?,epoch=epoch+1 WHERE id=?',(body.enabled,project))
            core.audit(c,s,'project.grant.yu' if body.enabled else 'project.revoke.yu',project)
            return dict(ok=True)

    @app.get('/api/v1/research/projects/{project}/notes')
    def notes(project:int,s=Depends(core.access)):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            p=access(c,s,project)
            out=[]
            for x in c.execute('SELECT * FROM research_notes WHERE project=? ORDER BY rowid DESC',(project,)):
                out.append(dict(x))
            if out:
                valid={}
                for key in set(x['cohort'] for x in out):
                    try:
                        data=provider(core,'cohorts.read.v1')(c,s,p,key)
                        valid[key]={a['case'] for a in data['rows'] if a['included']}
                    except HTTPException as exc:
                        if exc.status_code not in (404,409):raise
                        valid[key]=set()
                out=[x for x in out if x['subject'] in valid[x['cohort']]]
            core.audit(c,s,'project.notes',project)
            return out

    @app.post('/api/v1/research/projects/{project}/notes')
    def observe(project:int,body:Note,s=Depends(core.access)):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            p=access(c,s,project)
            data=provider(core,'cohorts.read.v1')(c,s,p,body.cohort)
            require(any(r['included'] and r['case']==body.case for r in data['rows']),'请选择入组样本')
            require(body.text.strip(),'请填写观察记录')
            if body.dataset:provider(core,'datasets.link.v1')(c,s,p,body.dataset,body.cohort,body.case)
            key=(project,body.cohort,body.dataset,body.case)
            latest=c.execute('SELECT coalesce(max(version),0) FROM research_notes WHERE project=? AND cohort=? AND dataset=? AND subject=?',key).fetchone()[0]
            require(body.version==latest,'观察已更新，请刷新',409)
            c.execute('INSERT INTO research_notes(project,cohort,dataset,subject,version,body,actor) VALUES(?,?,?,?,?,?,?)',(*key,latest+1,body.text.strip(),s['actor']))
            core.audit(c,s,'project.observe',project)
            return dict(version=latest+1)
