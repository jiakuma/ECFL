import json, sqlite3, secrets, time, os
from contextlib import contextmanager
from pathlib import Path
from fastapi import HTTPException, Request

# Local synthetic identities only. No client-supplied permissions.
SITES={'H01':'解放军总医院','H02':'肿瘤医院','H03':'中日友好医院'}
if os.getenv('ECFL_CLINICAL_DEMO')=='1':
    SITES={'H01':'青岚市第一医院','H02':'澄江大学附属肿瘤医院','H03':'安和区中心医院'}
USERS = {
    'chen': ('陈医生', {'a':'甲医院', 'b':'乙医院',**SITES,'IDC':'独立影像样本'}, True),
    'lin': ('林医生', {'a':'甲医院'}, False),
    'review': ('沈审核员', {'a':'甲医院','b':'乙医院',**SITES}, False),
    'admin': ('系统管理员', {'a':'甲医院','b':'乙医院',**SITES,'IDC':'独立影像样本'}, False),
}

USERS['yu']=('余研究员',dict(SITES),True)

class Platform:
    def __init__(self, db):
        self.db = Path(db)
        self.cookie=os.getenv('ECFL_COOKIE','ecfl_demo')
        self.providers = {}
        self.startup = []
        self.shutdown = []
        self.db.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as c:
            c.execute('PRAGMA journal_mode=WAL')
            c.executescript("""
            CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, actor TEXT, org TEXT, expires INTEGER);
            CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, actor TEXT, org TEXT, action TEXT, target TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS migrations(module TEXT, version INTEGER, PRIMARY KEY(module,version));
            """)

    @contextmanager
    def connect(self):
        c = sqlite3.connect(self.db, timeout=10)
        c.row_factory = sqlite3.Row
        try:
            with c:
                yield c
        finally:
            c.close()

    def migrate(self, module, steps):
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            version = c.execute('SELECT coalesce(max(version),0) FROM migrations WHERE module=?',(module,)).fetchone()[0]
            if version > len(steps):
                raise RuntimeError(f'Incompatible schema: {module}')
            for i, step in enumerate(steps[version:],version+1):
                step(c)
                c.execute('INSERT INTO migrations VALUES (?,?)',(module,i))

    def session(self, request: Request):
        with self.connect() as c:
            s = c.execute('SELECT * FROM sessions WHERE token=? AND expires>?',(request.cookies.get(self.cookie),time.time())).fetchone()
        if not s or s['actor'] not in USERS:
            raise HTTPException(401,'请重新登录')
        name, orgs, write = USERS[s['actor']]
        if s['org'] not in orgs:
            raise HTTPException(403,'无机构权限')
        return dict(actor=s['actor'], name=name, org=s['org'], orgs=orgs, write=write,
                    review=s['actor']=='review',admin=s['actor']=='admin')

    def access(self, request: Request):
        s = self.session(request)
        if request.headers.get('X-Context') != s['actor']+':'+s['org']:
            raise HTTPException(409,'身份或机构已切换，请刷新')
        if s['admin']:
            raise HTTPException(403,'管理身份无临床权限')
        if s['actor']=='yu' and not request.url.path.startswith('/api/v1/research/'):
            raise HTTPException(403,'限项目授权范围')
        if s['review'] and not request.url.path.startswith('/api/v1/reviews'):
            raise HTTPException(403,'限复核工作区')
        if request.method != 'GET' and not (s['write'] or s['review']):
            raise HTTPException(403,'仅可查阅')
        return s

    def audit(self,c,s,action,target=''):
        c.execute('INSERT INTO audit(actor,org,action,target) VALUES (?,?,?,?)',(s['actor'],s['org'],action,str(target)))

    def login(self,request,response,actor,org):
        if actor not in USERS or org not in USERS[actor][1]:
            raise HTTPException(403,'无机构权限')
        token = secrets.token_urlsafe(32)
        with self.connect() as c:
            c.execute('DELETE FROM sessions WHERE token=? OR expires<=?',(request.cookies.get(self.cookie),time.time()))
            c.execute('INSERT INTO sessions VALUES (?,?,?,?)',(token,actor,org,time.time()+28800))
            self.audit(c,dict(actor=actor,org=org),'session.start')
        response.set_cookie(self.cookie,token,httponly=True,samesite='strict',max_age=28800)
