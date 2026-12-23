"""Read only the public slide collection. Never expose the label or macro."""
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from fastapi import Depends,HTTPException,Response

ROOT=Path(__file__).resolve().parents[2]/'.runtime'/'slides'
NAMES={'A7RE':'TCGA-V5-A7RE-01Z-00-DX1','AASV':'TCGA-V5-AASV-01A-01-TS1','AASX':'TCGA-V5-AASX-11A-01-TS1'}

@lru_cache(maxsize=3)
def slide(key):
    if key not in NAMES or not (ROOT/(key+'.svs')).is_file():
        raise HTTPException(404,'未安装此切片')
    try:
        from openslide import OpenSlide
        from openslide.deepzoom import DeepZoomGenerator
        s=OpenSlide(ROOT/(key+'.svs'))
        return s,DeepZoomGenerator(s,tile_size=512,overlap=1)
    except (ImportError,OSError,RuntimeError) as exc:
        raise HTTPException(503,'无法读取切片，请检查 OpenSlide 和样本文件') from exc

def attach_slides(app,core,public):
    @app.get('/api/v1/slides')
    def listing(s=Depends(public)):
        with core.connect() as c:core.audit(c,s,'slides.list')
        return [dict(key=k,name=v) for k,v in NAMES.items() if (ROOT/(k+'.svs')).is_file()]

    @app.get('/api/v1/slides/{key}')
    def info(key:str,s=Depends(public)):
        src,dz=slide(key)
        with core.connect() as c:core.audit(c,s,'slides.view',key)
        return dict(width=src.dimensions[0],height=src.dimensions[1],levels=dz.level_count,
                    objective=float(src.properties['openslide.objective-power']),
                    mpp=float(src.properties['openslide.mpp-x']))

    @app.get('/api/v1/slides/{key}/{z}/{x}/{y}')
    def tile(key:str,z:int,x:int,y:int,s=Depends(public)):
        _,dz=slide(key)
        if not 0<=z<dz.level_count or not 0<=x<dz.level_tiles[z][0] or not 0<=y<dz.level_tiles[z][1]:
            raise HTTPException(404,'图块超出切片范围')
        buf=BytesIO()
        dz.get_tile(z,(x,y)).save(buf,'JPEG',quality=90)
        return Response(buf.getvalue(),media_type='image/jpeg',headers={'Cache-Control':'private, no-store'})
