"""Offline Windows OCR. Cache only in a local opt-in directory for fixture imports."""
import asyncio,io,hashlib,os,json
import re
from pathlib import Path

async def recognize(data):
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import InMemoryRandomAccessStream,DataWriter
    from winrt.windows.graphics.imaging import BitmapDecoder,BitmapPixelFormat,BitmapAlphaMode
    stream=InMemoryRandomAccessStream()
    writer=DataWriter(stream)
    writer.write_bytes(data)
    await writer.store_async()
    stream.seek(0)
    decoder=await BitmapDecoder.create_async(stream)
    bitmap=await decoder.get_software_bitmap_converted_async(BitmapPixelFormat.BGRA8,BitmapAlphaMode.IGNORE)
    engine=OcrEngine.try_create_from_user_profile_languages()
    result=await engine.recognize_async(bitmap)
    # OCR may return all labels first and then the values. Only join an
    # isolated name label with a unique, horizontally aligned name candidate.
    lines=list(result.lines)
    text=[line.text for line in lines]
    for i,line in enumerate(lines):
        if not line.words or re.sub(r'\s+','',line.text) not in ('姓名：','姓名:','姓名'):continue
        anchor=line.words[len(line.words)-1].bounding_rect
        first=line.words[0].bounding_rect
        candidates=[]
        for j,other in enumerate(lines):
            if not other.words or not re.fullmatch(r'[\u4e00-\u9fa5]{2,4}',other.text.replace(' ','')):continue
            b=other.words[0].bounding_rect
            if (0 <= b.x-anchor.x-anchor.width <= 12*first.height and
                abs((b.y+b.height/2)-(first.y+first.height/2))<0.48*first.height):
                candidates.append(j)
        if len(candidates)==1:
            j=candidates[0]
            text[i]='姓名：'+text[j]
            text[j]=''
    # Some OCR engines read each column top-to-bottom. Retain the original
    # lines and add spatially associated cells for visual review.
    from .lab_table import align_cells
    cells=[]
    for i,line in enumerate(lines):
        if not line.words:continue
        start=line.words[0].bounding_rect
        end=line.words[len(line.words)-1].bounding_rect
        cells.append(((start.x+end.x+end.width)/2,start.y+start.height/2,start.height,text[i]))
    return '\n'.join(text+align_cells(cells))

def read(data):
    cache=os.getenv('ECFL_OCR_CACHE')
    if cache:
        f=Path(cache)/('layout4-'+hashlib.sha256(data).hexdigest()+'.txt')
        if f.exists():return f.read_text('utf8')
    text=asyncio.run(recognize(data))
    if cache:
        f.parent.mkdir(exist_ok=True,parents=True)
        f.write_text(text,'utf8')
    return text

