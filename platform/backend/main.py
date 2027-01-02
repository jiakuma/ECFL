import os, json, importlib
from pathlib import Path
from fastapi import FastAPI, Request, Response, Depends, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from .platform import Platform, USERS
from assemble import DIST
from contextlib import asynccontextmanager

ROOT = Path(__file__).resolve().parents[1]

def create():
    @asynccontextmanager
    async def lifespan(app):
        for start in core.startup:
            start()
        try:
            yield
        finally:
            for close in reversed(core.shutdown):
                close()
    app = FastAPI(title='ECFL V2 · 本地演示',lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=['127.0.0.1','localhost','testserver'])
    core = Platform(os.getenv('ECFL_DB', ROOT/'.runtime/ecfl.sqlite'))
    app.state.core=core
    dist=DIST
    installed = json.loads((dist/'modules.json').read_text('utf8'))
    for name in installed:
        if not name.isidentifier():
            raise ValueError(name)
        importlib.import_module(f'modules.{name}.api').install(app,core)

    @app.middleware('http')
    async def local(request: Request,call_next):
        if request.method not in ('GET','HEAD') and request.headers.get('X-ECFL') != 'demo':
            return JSONResponse({'detail':'无效请求'},403)
        result = await call_next(request)
        result.headers['Cache-Control']='no-store'
        return result

    @app.get('/api/v1/health')
    def health():
        return dict(status='ok',modules=installed)

    @app.get('/api/v1/identities')
    def identities():
        return {key:val[0] for key,val in USERS.items()}

    @app.post('/api/v1/login')
    def login(request: Request,response: Response,actor:str):
        org='H01' if actor=='yu' or (core.db.name=='ecfl.sqlite' and actor in ('review','chen','admin')) else 'a'
        core.login(request,response,actor,org)
        return {'ok': True}

    @app.get('/api/v1/session')
    def session(s=Depends(core.session)):
        return s

    @app.get('/api/v1/audit')
    def history(request: Request,s=Depends(core.session)):
        if not s['admin'] or request.headers.get('X-Context')!='admin:'+s['org']:
            raise HTTPException(403,'仅限管理员')
        with core.connect() as c:
            core.audit(c,s,'audit.read')
            return [dict(x) for x in c.execute('SELECT * FROM audit WHERE org=? ORDER BY id DESC LIMIT 200',(s['org'],))]

    @app.post('/api/v1/switch')
    def switch(request: Request,response: Response,org:str,s=Depends(core.session)):
        core.login(request,response,s['actor'],org)
        return {'ok': True}

    @app.post('/api/v1/logout')
    def logout(request: Request,response: Response,s=Depends(core.session)):
        with core.connect() as c:
            c.execute('DELETE FROM sessions WHERE token=?',(request.cookies.get(core.cookie),))
            core.audit(c,s,'session.end')
        response.delete_cookie(core.cookie)
        return {'ok': True}

    app.mount('/', StaticFiles(directory=dist,html=True))
    return app
