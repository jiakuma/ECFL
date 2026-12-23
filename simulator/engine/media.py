"""Synthetic geometry for viewer tests. No diagnostic images or derived clinical labels."""
from pathlib import Path
from hashlib import sha256
import numpy as np
from PIL import Image,ImageDraw
from pydicom.dataset import FileDataset,FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian,CTImageStorage

def number(key):
    return int(sha256(key.encode()).hexdigest()[:32],16)

def uid(key):return '2.25.'+str(number('ECFL-SIM-1:'+key))

def scope(path,person,ev):
    rng=np.random.default_rng(number(ev['id']))
    y,x=np.mgrid[-1:1:512j,-1:1:512j]
    r=np.hypot(x-rng.uniform(-.18,.18),y-rng.uniform(-.16,.16))
    theta=np.arctan2(y,x)
    lum=0.2+0.76*np.clip((r-.1)*1.8,0,1)
    waves=1+.13*np.sin(r*38+1.6*np.sin(6*theta)+rng.random()*6)+rng.normal(0,.04,r.shape)
    im=np.stack([205*lum,108*lum,94*lum],axis=-1)*waves[...,None]
    im[np.hypot(x,y)>.98]=0
    image=Image.fromarray(np.clip(im,0,255).astype('uint8'))
    draw=ImageDraw.Draw(image)
    draw.rectangle((0,0,511,25),fill='#142127')
    draw.text((8,5),'SYNTHETIC PHANTOM     '+ev['id'],fill='white',font_size=14)
    image.save(path)

def series(folder,person,ev,n):
    study=uid(ev['id']); series_id=uid(ev['id']+'/axial')
    rng=np.random.default_rng(number(ev['id']))
    y,x=np.mgrid[-1:1:192j,-1:1:192j]
    shift=rng.uniform(-.05,.05)
    for i in range(n):
        z=(i-(n-1)*.5)/n
        a=np.full((192,192),-1000.)
        outer=x*x/.82+y*y/.54+z*z*.45
        a[outer<1]=-90
        a[outer<.88]=36
        for sign in (-1,1):
            a[((x-sign*.38)/.245)**2+((y+.03)/.47)**2+z*z*1.9<1]=-760
        a[(x-.05)**2+(y-.43)**2<.011]=650
        a[(x-shift)**2+(y-.18)**2<.003]=-120
        a+=rng.normal(0,8,a.shape)
        meta=FileMetaDataset()
        meta.MediaStorageSOPClassUID=CTImageStorage
        meta.MediaStorageSOPInstanceUID=uid(ev['id']+'/'+str(i))
        meta.TransferSyntaxUID=ExplicitVRLittleEndian
        meta.ImplementationClassUID=uid('generator')
        ds=FileDataset(None,{},file_meta=meta,preamble=bytes(128))
        ds.SOPClassUID=meta.MediaStorageSOPClassUID
        ds.SOPInstanceUID=meta.MediaStorageSOPInstanceUID
        ds.StudyInstanceUID=study;ds.SeriesInstanceUID=series_id
        ds.FrameOfReferenceUID=uid(ev['id']+'/space')
        ds.PatientName='SIMULATION^ONLY';ds.PatientID=person['code']
        ds.PatientSex={'男':'M','女':'F'}[person['sex']]
        ds.PatientBirthDate=person['born'].replace('-','')
        ds.StudyDate=ds.AcquisitionDate=ds.ContentDate=ev['when'][:10].replace('-','')
        ds.StudyTime=ds.AcquisitionTime=ds.ContentTime=ev['when'][11:].replace(':','')+'00'
        ds.StudyID=ev['id'][-4:];ds.AccessionNumber=sha256(ev['id'].encode()).hexdigest()[:12]
        ds.SeriesNumber=1;ds.InstanceNumber=i+1;ds.Modality='CT';ds.ReferringPhysicianName=''
        ds.StudyDescription='SYNTHETIC TEST PHANTOM'
        ds.SeriesDescription='SIMULATED GEOMETRY - NOT FOR DIAGNOSIS'
        ds.ImageType=['DERIVED','SECONDARY','AXIAL']
        ds.Manufacturer='ECFL SIM';ds.PatientPosition='HFS';ds.PositionReferenceIndicator=''
        ds.PixelSpacing=[2.,2.];ds.SliceThickness=3;ds.SpacingBetweenSlices=3
        ds.ImagePositionPatient=[-191.,-191.,float(i*3)]
        ds.ImageOrientationPatient=[1.,0.,0.,0.,1.,0.]
        ds.Rows=ds.Columns=192;ds.SamplesPerPixel=1
        ds.PhotometricInterpretation='MONOCHROME2'
        ds.BitsAllocated=ds.BitsStored=16;ds.HighBit=15;ds.PixelRepresentation=1
        ds.RescaleSlope=1;ds.RescaleIntercept=0;ds.RescaleType='HU'
        ds.WindowCenter=40;ds.WindowWidth=400;ds.BurnedInAnnotation='NO'
        ds.PixelData=a.astype('<i2').tobytes()
        dest=folder/(ev['id']+'-'+str(i+1).zfill(4)+'.dcm')
        ds.save_as(dest,enforce_file_format=True)
        yield dest,dict(study=study,series=series_id,sop=ds.SOPInstanceUID,instance=i+1,z=i*3)
