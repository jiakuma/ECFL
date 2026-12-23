"""Build spatially sorted, header-free CT voxel arrays for local viewing."""
from pathlib import Path
from io import BytesIO
from functools import lru_cache
import json
import numpy as np
from pydicom import dcmread
from fastapi import Depends,HTTPException,Response

ROOT=Path(__file__).resolve().parents[2]/'.runtime/idc'
SAMPLES={'AA7D':'轴位 · 纵隔','A8ER':'轴位 · 平扫','A8EX':'冠状位 · 肺窗','A8EQ':'冠状位 · 纵隔'}

def check(ok):
    if not ok:raise HTTPException(422,'序列空间信息不完整或不一致，无法重建')

def arrange(datasets):
    slices=[(ds,file) for ds,file in datasets if 'LOCALIZER' not in ds.get('ImageType',[])]
    check(len(slices)>=2)
    first=slices[0][0]
    orientation=np.array(first.ImageOrientationPatient,float).reshape(2,3)
    spacing=np.array(first.PixelSpacing,float)
    check(np.allclose(orientation@orientation.T,np.eye(2),atol=1e-4) and np.all(spacing>0))
    normal=np.cross(*orientation)
    axial=np.allclose(orientation,[[1,0,0],[0,1,0]],atol=.001)
    coronal=np.allclose(orientation,[[1,0,0],[0,0,-1]],atol=.04)
    check(axial or coronal)
    check(first.Rows*first.Columns*len(slices)<=40000000)
    seen=set()
    for ds,_ in slices:
        check(ds.Modality=='CT' and ds.PhotometricInterpretation=='MONOCHROME2' and int(ds.get('NumberOfFrames',1))==1)
        check(all(ds[k].value==first[k].value for k in ('Rows','Columns','PatientID','StudyInstanceUID','SeriesInstanceUID','FrameOfReferenceUID')))
        check(np.allclose(ds.PixelSpacing,spacing) and np.allclose(ds.ImageOrientationPatient,orientation.ravel(),atol=1e-5))
        check(ds.SOPInstanceUID not in seen)
        seen.add(ds.SOPInstanceUID)
    slices.sort(key=lambda v:float(np.dot(v[0].ImagePositionPatient,normal)),reverse=axial)
    xyz=np.array([ds.ImagePositionPatient for ds,_ in slices],float)
    distances=np.diff(xyz@normal)
    dz=float(np.median(distances))
    check(abs(dz)>.01 and np.allclose(np.diff(xyz,axis=0),normal*dz,atol=.01))
    dims=[int(first.Columns),int(first.Rows),len(slices)]
    pitch=[float(spacing[1]),float(spacing[0]),abs(dz)]
    if coronal:
        dims[1:]=dims[:0:-1]
        pitch[1:]=pitch[:0:-1]
    return slices,dict(dims=dims,pitch=pitch,axis=orientation[0,:2].tolist(),plane=0 if axial else 1,count=len(slices),oblique=bool(abs(orientation[0,1])>.001))

def render(slices,meta):
    data=np.empty(tuple(reversed(meta['dims'])),dtype='<i2')
    for i,(header,file) in enumerate(slices):
        ds=dcmread(file if isinstance(file,Path) else BytesIO(file))
        check(ds.SOPInstanceUID==header.SOPInstanceUID)
        hu=ds.pixel_array.astype('float32')*float(ds.RescaleSlope)+float(ds.RescaleIntercept)
        target=data[i] if meta['plane']==0 else data[:,i,:]
        target[:]=np.clip(np.rint(hu),-32768,32767)
    return Response(data.tobytes(),media_type='application/octet-stream',headers={'X-Volume':json.dumps(meta),'Cache-Control':'no-store'})

@lru_cache(maxsize=4)
def sample(key):
    if key not in SAMPLES:raise HTTPException(404,'找不到样本')
    folder=ROOT/('TCGA-VR-'+key)
    paths=[p for p in folder.rglob('*.dcm') if p.resolve().is_relative_to(ROOT.resolve())]
    if not paths:raise HTTPException(404,'本机未安装公开 CT 样本')
    return arrange([(dcmread(p,stop_before_pixels=True),p) for p in paths])

def attach(app,core,provider):
    def public(s=Depends(core.access)):
        if s['org']!='IDC':raise HTTPException(403,'请切换至独立影像样本')
        return s

    from .slides import attach_slides
    attach_slides(app,core,public)

    @app.get('/api/v1/ct/samples')
    def samples(s=Depends(public)):
        with core.connect() as c:core.audit(c,s,'ct.samples')
        return [dict(key=k,label=v,**sample(k)[1]) for k,v in SAMPLES.items() if (ROOT/('TCGA-VR-'+k)).is_dir()]

    @app.get('/api/v1/ct/samples/{key}')
    def voxels(key:str,s=Depends(public)):
        data=sample(key)
        with core.connect() as c:core.audit(c,s,'ct.view',key)
        return render(*data)

    @app.get('/api/v1/ct/patient/{pid}/{rid}/{version}')
    def study(pid:int,rid:int,version:int,revision:str,s=Depends(core.access)):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            records=provider('governance.events.v1')(c,s,pid)
            anchor=next((r for r in records if r['id']==rid and r['version']==version and r['dicom'].get('Modality')=='CT'),None)
            if not anchor:raise HTTPException(404,'影像已撤回或版本已变化')
            uid=anchor['dicom'].get('SeriesInstanceUID')
            check(uid)
            series=[r for r in records if r['dicom'].get('SeriesInstanceUID')==uid and
                    (r['event']==anchor['event'] or (anchor['event'].startswith('doc-') and r['event'].startswith('doc-')))]
            if ','.join(sorted(f"{r['id']}-{r['version']}" for r in series))!=revision:raise HTTPException(409,'序列已更新，请重新打开')
            images=[]
            for r in series:
                _,raw=provider('governance.read.v1')(c,s,pid,r['id'],r['version'])
                ds=dcmread(BytesIO(raw['original']),stop_before_pixels=True)
                check(ds.PatientID==raw['person']['code'])
                images.append((ds,raw['original']))
            core.audit(c,s,'ct.volume',f'{pid}:{rid}:{version}')
        return render(*arrange(images))
