"""Shared transport and version checks. Business providers are installed by modules."""
import json,hashlib
from fastapi import HTTPException

def require(ok,detail,status=422):
    if not ok:raise HTTPException(status,detail)

def provider(core,key):
    require(key in core.providers,'未装配所需服务 · '+key,503)
    return core.providers[key]

def dump(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)

def digest(obj):
    return hashlib.sha256(dump(obj).encode()).hexdigest()

def check_preview(expected,result):
    require(expected==digest(result),'资料或规则已改变，请重新预览',409)

def project_access(core,c,s,project):
    c.execute('BEGIN IMMEDIATE')
    return provider(core,'projects.access.v1')(c,s,project)

def validate(core,c,s,p,data):
    require(data['plan']==p['plan'],'项目方案已变化，请重新冻结队列',409)
    provider(core,'projects.sources.v1')(c,s,p,data['refs'])
