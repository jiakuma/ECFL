from fastapi import Depends,HTTPException,Response
from datetime import datetime,date
import json

def stamp(x):
    for value in (x['when'],x['day']):
        if not value:continue
        try:
            if len(value)==10:return date.fromisoformat(value).isoformat()
            return datetime.fromisoformat(value).isoformat(timespec='minutes')
        except (ValueError,TypeError):pass
    return ''

def install(app,core):
    def provider(key):
        if key not in core.providers:raise HTTPException(503,'病程需要患者、资料和复核模块')
        return core.providers[key]

    def summary(c,s,pid):
        if not all(key in core.providers for key in ('governance.events.v1','materials.index.v1','patient.identity.v1')):
            return None
        documents=[r for r in provider('governance.events.v1')(c,s,pid) if not r['media']]
        latest=max(documents,key=lambda r:(stamp(r),r['id']),default=None)
        return dict(count=len(documents),date=stamp(latest)[:10] if latest else '',
                    kind=latest['kind'] if latest else '',stage=latest['stage'] if latest else '')
    core.providers['course.summary.v1']=summary

    @app.get('/api/v1/course/{pid}')
    def course(pid:int,s=Depends(core.access)):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            rows=provider('governance.events.v1')(c,s,pid)
            images={}
            for x in rows:
                if x['media']:images[x['event']]=images.get(x['event'],0)+1
            events=[dict(x,stamp=stamp(x),images=images.get(x['event'],0)) for x in rows if not x['media']]
            core.audit(c,s,'course.read',pid)
            return sorted(events,key=lambda x:(x['stamp'],x['id']),reverse=True)

    @app.get('/api/v1/course/{pid}/{rid}/{version}')
    def evidence(pid:int,rid:int,version:int,original:bool=False,s=Depends(core.access)):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            r,raw=provider('governance.read.v1')(c,s,pid,rid,version)
            core.audit(c,s,'course.original' if original else 'course.history',f'{rid}:{version}')
            if original:
                return Response(raw['original'],media_type=raw['mime'],headers={'X-Content-Type-Options':'nosniff'})
            return provider('governance.trace.v1')(c,s,rid)
