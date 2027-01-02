"""Live publication views. No replicas of withdrawn clinical data."""
import json
from fastapi import HTTPException,Depends
from pydantic import BaseModel,Field

class Feedback(BaseModel):
    version:int
    field:int=Field(ge=0)
    reason:str=Field(min_length=1,max_length=400)
    identity:bool=False

def attach(app,core,get):
    def service(key):
        if key not in core.providers:raise HTTPException(503,'未启用所需业务模块')
        return core.providers[key]

    def records(c,s,pid,*,text_kinds=(),include_digest=False):
        p=service('patient.identity.v1')(c,s,pid)
        index=service('materials.index.v1')(c,s,pid)
        out=[]
        for row in c.execute("""SELECT id,material,version,person,fields,digest FROM reviews WHERE org=?
                AND state='已发布' AND json_extract(person,'$.id')=?""",(s['org'],pid)):
            src=index.get(row['material'])
            old=json.loads(row['person'])
            if not src or row['digest']!=src['digest'] or any(p[k]!=old[k] for k in ('id','code','name')):continue
            meta=src['meta']
            fields=json.loads(row['fields'])
            values={f['key']:f['value'] for f in fields}
            key=str(row['id'])
            event=f"{meta['batch']}/{meta['event']}" if meta.get('batch') and meta.get('event') else 'doc-'+key
            if meta.get('origin') and meta.get('accession'):
                event='order/'+meta['origin']['system']+'/'+meta['accession']
            out.append(dict(id=row['id'],version=row['version'],material=row['material'],fields=fields,
                event=event,kind=values.get('报告类型') or meta.get('kind') or '资料',filename=src['filename'],
                title=meta.get('title') or values.get('报告类型') or src['filename'],
                stage=values.get('诊疗阶段') or meta.get('stage') or '未分期',when=meta.get('when'),
                day=values.get('报告日期') or meta.get('day'),signed=meta.get('signed'),available=meta.get('available'),
                encounter=meta.get('encounter'),accession=meta.get('accession'),dept=meta.get('dept'),
                media=(values.get('报告类型') or meta.get('kind')) in ('CT 切片','内镜关键帧') or src['filename'].lower().endswith('.dcm'),
                dicom=meta.get('dicom') or {},code=p['code']))
        for item in out:
            if include_digest:
                src=index[item['material']]
                item['digest']=src['digest']
                if not s.get('research_materials'):
                    item['origin']=src['meta'].get('origin',{})
            if item['kind'] in text_kinds and not item['media']:
                row=c.execute("SELECT parsed FROM reviews WHERE id=? AND org=? AND version=? AND state='已发布'",
                              (item['id'],s['org'],item['version'])).fetchone()
                item['source_text']=json.loads(row[0] or '{}').get('text','') if row else ''
        return out

    def read(c,s,pid,rid,version):
        r,raw=get(c,s,rid)
        old=json.loads(r['person'])
        if r['state']!='已发布' or old['id']!=pid or any(raw['person'][k]!=old[k] for k in ('id','name','code')):
            raise HTTPException(404,'报告已撤回或不可访问')
        if r['version']!=version:raise HTTPException(409,'版本已变更，请重新打开')
        return r,raw

    core.providers['governance.events.v1']=records
    core.providers['governance.read.v1']=read
    def trace(c,s,rid):
        history=c.execute("""SELECT version,action,actor,created,fields FROM review_history
            WHERE review=? AND action IN ('发布','撤回','反馈撤回') ORDER BY version DESC""",(rid,))
        return [dict(version=x['version'],action=x['action'],created=x['created'],actor=x['actor'],
                     values=[f['value'] for f in json.loads(x['fields'])] if x['action']=='发布' else []) for x in history]
    core.providers['governance.trace.v1']=trace

    @app.post('/api/v1/publications/{pid}/{rid}/feedback')
    def feedback(pid:int,rid:int,body:Feedback,s=Depends(core.access)):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            r,raw=read(c,s,pid,rid,body.version)
            fields=json.loads(r['fields'])
            if body.field>=len(fields) or not body.reason.strip():raise HTTPException(422,'请选择字段并填写依据')
            note='字段反馈 · '+fields[body.field]['key']+' · '+body.reason.strip()
            affected=[rid]
            if body.identity:
                index=service('materials.index.v1')(c,s,pid)
                m=raw['meta']
                keys=[r['material']]
                if m.get('event') and m.get('batch'):
                    keys=[k for k,v in index.items() if all(v['meta'].get(a)==m[a] for a in ('batch','event'))]
                service('materials.hold.v1')(c,s,keys)
                affected=[a[0] for a in c.execute("SELECT id FROM reviews WHERE org=? AND material IN (SELECT value FROM json_each(?))",(s['org'],json.dumps(keys)))]
            for key in affected:
                row=c.execute('SELECT * FROM reviews WHERE id=? AND org=?',(key,s['org'])).fetchone()
                v=row['version']+1
                parsed=json.loads(row['parsed'] or '{"flags":[]}')
                if body.identity:parsed['flags'].append('归属隔离')
                c.execute("""UPDATE reviews SET state='待复核',version=?,note=?,parsed=? WHERE id=?""",
                          (v,note,json.dumps(parsed,ensure_ascii=False),key))
                c.execute("""INSERT INTO review_history(review,version,action,actor,note,fields,person,digest)
                       VALUES(?,?,?,?,?,?,?,?)""",(key,v,'归属隔离' if body.identity else '反馈撤回',s['actor'],note,row['fields'],row['person'],row['digest']))
                core.audit(c,s,'publication.feedback',f'{key}:{v}')
            return dict(affected=len(affected),state='待复核')
