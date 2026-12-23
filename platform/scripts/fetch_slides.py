"""Fetch only public TCGA-ESCA slides. Verify GDC file checksums before publishing."""
from pathlib import Path
import urllib.request,hashlib,shutil
root=Path(__file__).resolve().parents[1]/'.runtime'/'slides'
samples=[
 ('A7RE','3ed0e952-1315-4c10-b77f-e387c8456f1b','2cefb5760a8acab7dfed8737dda8d0ef'),
 ('AASV','5408a4a9-a97c-434d-89dc-7deb2d7e472b','4d28e94eaec193977bb5e51836dad3c1'),
 ('AASX','94219ce6-e8a4-4f32-8b28-ae26b78c01c9','4df2772f73f738a333e57e6f78a1560f')]
def fetch(row):
    key,uid,expected=row
    target=root/(key+'.svs')
    part=target.with_suffix('.part')
    def valid(p):
        with p.open('rb') as f:return hashlib.file_digest(f,'md5').hexdigest()==expected
    if target.exists() and valid(target):return
    url='https://api.gdc.cancer.gov/data/'+uid
    with part.open('wb') as out:
        while True:
            start=out.tell()
            req=urllib.request.Request(url,headers={'Range':f'bytes={start}-{start+8*1024*1024-1}'})
            with urllib.request.urlopen(req,timeout=120) as res:
                if res.status==200:out.seek(0)
                shutil.copyfileobj(res,out)
                if res.status==200 or out.tell()==int(res.headers['Content-Range'].split('/')[-1]):break
                if out.tell()<=start:raise IOError('Incomplete response')
    if not valid(part):raise ValueError(key+' checksum mismatch')
    part.replace(target)
    print(key,target.stat().st_size,flush=True)
if __name__=='__main__':
    from concurrent.futures import ThreadPoolExecutor
    root.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(3) as pool:list(pool.map(fetch,samples))
