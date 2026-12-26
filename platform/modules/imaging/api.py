"""Patient-bound, versioned, on-demand frame rendering for local viewing."""
import io
from fastapi import Depends,HTTPException,Response,Query
from PIL import Image
from pydicom import dcmread

def decode(raw,width=400,level=40):
    kind=raw['meta'].get('kind')
    stream=io.BytesIO(raw['original'])
    if raw['mime']=='application/dicom':
        import numpy as np
        ds=dcmread(stream)
        if ds.Modality!='CT' or int(getattr(ds,'NumberOfFrames',1))!=1 or ds.Rows*ds.Columns>16777216 or ds.PhotometricInterpretation not in ('MONOCHROME1','MONOCHROME2'):
            raise HTTPException(422,'暂不支持该影像格式')
        if str(getattr(ds,'PatientID',''))!=raw['meta'].get('verified_dicom_id',raw['person']['code']):raise HTTPException(409,'影像患者编号待核实')
        hu=ds.pixel_array.astype('float32')*float(getattr(ds,'RescaleSlope',1))+float(getattr(ds,'RescaleIntercept',0))
        gray=np.clip((hu-level)/width+.5,0,1)*255
        image=Image.fromarray((255-gray if ds.PhotometricInterpretation=='MONOCHROME1' else gray).astype('uint8'))
    elif kind=='内镜关键帧' and raw['mime'].startswith('image/'):
        image=Image.open(stream).convert('RGB')
    else:raise HTTPException(404,'无关联图像')
    return image

def install(app,core):
    # Cache only decoder verdicts for immutable content, never patient images.
    from collections import OrderedDict
    from threading import Lock
    verdicts=OrderedDict()
    lock=Lock()
    def readable(c,s,pid,r):
        key=(s['org'],pid,r['code'],r['id'],r['version'],r['digest'])
        with lock:
            if key in verdicts:return verdicts[key]
        _,raw=provider('governance.read.v1')(c,s,pid,r['id'],r['version'])
        try:
            decode(raw).close()
            ok=True
        except Exception:
            ok=False
        with lock:
            verdicts[key]=ok
            if len(verdicts)>4096:verdicts.popitem(last=False)
        return ok
    core.providers['imaging.readable.v1']=readable

    def provider(name):
        if name not in core.providers:raise HTTPException(503,'影像需要患者、资料和复核模块')
        return core.providers[name]

    from .volume import attach
    attach(app,core,provider)

    @app.get('/api/v1/imaging/{pid}')
    def studies(pid:int,s=Depends(core.access)):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            rows=provider('governance.events.v1')(c,s,pid)
            core.audit(c,s,'imaging.list',pid)
        groups={}
        for x in rows:
            if not x['media'] and x['kind'] not in ('内镜','CT','病理','补充报告'):continue
            tags=x['dicom']
            modality='CT' if x['kind'] in ('CT','CT 切片') or tags.get('Modality')=='CT' else '内镜'
            if x['kind'] in ('病理','补充报告'):modality='病理'
            if tags and tags.get('Modality')!='CT':continue
            key=x['event']
            if key.startswith('doc-') and tags.get('StudyInstanceUID'):key='study/'+tags['StudyInstanceUID']
            group=groups.setdefault((key,modality),dict(event=key,kind=modality,stamp=x['when'] or x['day'] or '',
                accession=x['accession'] or tags.get('StudyInstanceUID') or key,series={},reports=[]))
            if x['media']:
                uid=tags.get('SeriesInstanceUID') or ('内镜图组' if not tags else str(x['id']))
                seq=group['series'].setdefault(uid,dict(uid=uid,name=tags.get('SeriesDescription') or modality,frames=[]))
                try:order=int(tags.get('InstanceNumber',x['id']))
                except ValueError:order=x['id']
                seq['frames'].append(dict(id=x['id'],version=x['version'],order=order))
            else:
                group['reports'].append(dict(title=x['title'],id=x['id'],version=x['version'],
                    text='\n'.join(f['value'] for f in x['fields'] if f['key'] in ('影像诊断','检查结论','内镜诊断','内镜所见','影像意见'))))
        for group in groups.values():
            group['series']=list(group['series'].values())
            for seq in group['series']:seq['frames'].sort(key=lambda z:(z['order'],z['id']))
        return sorted(groups.values(),key=lambda x:x['stamp'],reverse=True)

    @app.get('/api/v1/imaging/{pid}/{rid}/{version}')
    def frame(pid:int,rid:int,version:int,width:int=Query(400,ge=1,le=5000),
              level:int=Query(40,ge=-1500,le=3000),thumb:bool=False,report:bool=False,
              zoom:int=Query(0,ge=0,le=5),x:int=Query(0,ge=0),y:int=Query(0,ge=0),s=Depends(core.access)):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            r,raw=provider('governance.read.v1')(c,s,pid,rid,version)
            core.audit(c,s,'imaging.report' if report else 'imaging.frame',f'{rid}:{version}')
        kind=raw['meta'].get('kind')
        if report and kind in ('CT','内镜','病理','补充报告') and raw['mime'] in ('application/pdf','image/png','image/jpeg','text/plain'):
            return Response(raw['original'],media_type=raw['mime'],headers={'X-Content-Type-Options':'nosniff'})
        try:
            image=decode(raw,width,level)
            if thumb:image.thumbnail((200,150))
            elif zoom:
                n=2**zoom
                if max(x,y)>=n:raise HTTPException(422,'超出切片范围')
                w,h=image.size
                image=image.crop((x*w//n,y*h//n,(x+1)*w//n,(y+1)*h//n))
            out=io.BytesIO()
            image.save(out,format='PNG')
            return Response(out.getvalue(),media_type='image/png')
        except HTTPException:raise
        except Exception as exc:raise HTTPException(422,'图像解码失败，请核对原件格式') from exc
