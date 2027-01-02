"""Local generator console, no connection to V2 required."""
import json,re,sys,os,shutil,time,threading,uuid,webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from simulate import create
from engine.facts import ROUTES
from engine.export import ERRORS
ROOT=Path(__file__).resolve().parent
RUNS=ROOT/'runs'
RUNS.mkdir(exist_ok=True)
PORT=int(os.getenv('SIM_PORT','8766'))
job={'state':'idle'}
lock=threading.Lock()

def pack(name):
    if not re.fullmatch('[a-zA-Z0-9_-]{1,80}',name):raise ValueError('批次名无效')
    path=(RUNS/name).resolve()
    if path.parent!=RUNS.resolve():raise ValueError('非法目录')
    return path

def info(path):
    data=json.loads((path/'summary.json').read_text('utf8'))
    data.pop('checksums',None)
    return dict(data,id=path.name,path=str(path),verified=(path/'verified.json').exists())

def generate(config):
    try:
        def progress(done,total):
            job.update(done=done,total=total,state='verifying' if done==total else 'busy')
        if config['profile']=='course16':
            from engine.course_links import refresh
            job['result']=refresh()
        else:
            create(pack(job['id']),progress=progress,**config)
        job.update(state='done')
    except Exception as exc:
        job.update(state='error',error=str(exc))
    finally:lock.release()

class Handler(BaseHTTPRequestHandler):
    def result(self,data,status=200,mime='application/json;charset=UTF-8'):
        b=data if isinstance(data,bytes) else json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(b)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.end_headers()
        self.wfile.write(b)

    def valid(self):
        return self.headers.get('Host') in (f'127.0.0.1:{PORT}',f'localhost:{PORT}')

    def do_GET(self):
        if not self.valid():return self.send_error(403)
        path=urlsplit(self.path).path
        if path in ('/samples','/diagnoses'):
            f=ROOT/'examples'/('diagnoses.pdf' if path=='/diagnoses' else 'clinical-samples.pdf')
            if not f.exists():return self.send_error(404)
            return self.result(f.read_bytes(),mime='application/pdf')
        if path=='/':return self.result((ROOT/'index.html').read_bytes(),mime='text/html;charset=UTF-8')
        if path=='/state':
            runs=[info(f.parent) for f in RUNS.glob('*/summary.json') if not f.parent.name.startswith('.') and not f.parent.is_symlink()]
            return self.result(dict(job=job,runs=sorted(runs,key=lambda r:r['id']),routes=ROUTES,faults=ERRORS))
        if path.startswith('/download/'):
            try:
                folder=pack(path.split('/')[2])
                if not (folder/'verified.json').exists():raise ValueError()
                file=RUNS/(folder.name+'.zip')
                if not file.exists():
                    tmp=RUNS/('.download-'+uuid.uuid4().hex)
                    base='input' if info(folder)['profile'] in ('governance','identity') else '.'
                    Path(shutil.make_archive(str(tmp),'zip',folder,base)).replace(file)
                self.send_response(200)
                self.send_header('Content-Type','application/zip')
                self.send_header('Content-Disposition',f'attachment; filename="{file.name}"')
                self.send_header('Content-Length',str(file.stat().st_size))
                self.end_headers()
                with file.open('rb') as f:shutil.copyfileobj(f,self.wfile)
                return
            except (ValueError,IndexError):return self.send_error(404)
        self.send_error(404)

    def do_POST(self):
        if not self.valid() or self.path!='/run' or self.headers.get('Origin')!='http://'+self.headers['Host'] or self.headers.get('X-Generator')!='1':
            return self.send_error(403)
        if not lock.acquire(False):return self.result({'error':'正在生成其他批次'},409)
        try:
            n=int(self.headers.get('Content-Length',0))
            if not 1<=n<=4096:raise ValueError('请求过大')
            cfg=json.loads(self.rfile.read(n))
            profile=cfg['profile'];count=int(cfg['count']);seed=int(cfg['seed'])
            media=int(cfg['media']);slices=int(cfg['slices']);choices=cfg['choices']
            if profile not in ('identity','course16','governance','clinical','standard','fault','scale') or not 1<=count<=(100000 if profile=='scale' else 1200):raise ValueError('人数超出范围')
            if profile in ('identity','governance','course16'):
                media=0
                choices=list(ROUTES)
            if not 1<=seed<=999999 or not 0<=media<=min(count,100) or not 2<=slices<=64:raise ValueError('请检查种子或影像数量')
            if not choices or not set(choices)<=ROUTES.keys():raise ValueError('请选择诊疗路径')
            config=dict(profile=profile,count=count,seed=seed,choices=choices,media=media,slices=slices)
            if profile=='identity':
                config['noise']=int(cfg.get('noise',10))
                if not 30<=count<=48 or not 0<=config['noise']<=100:raise ValueError('身份关联需 30 至 48 人，扰动比例 0 至 100')
            name='course16' if profile=='course16' else time.strftime('%Y%m%d-%H%M%S')+'-'+profile+'-'+uuid.uuid4().hex[:4]
            job.update(state='busy',id=name,done=0,total=count,error='')
            threading.Thread(target=generate,args=(config,),daemon=False).start()
        except Exception as exc:
            lock.release()
            return self.result({'error':str(exc)},400)
        self.result(dict(id=name),202)

if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
    url=f'http://127.0.0.1:{PORT}/'
    print(url,flush=True)
    if '--open' in sys.argv:webbrowser.open(url)
    server.serve_forever()
