"""Local-only Chinese retrieval. Model output can rank prompts but cannot execute queries."""
import hashlib,threading,os
from pathlib import Path
from functools import lru_cache

ROOT=Path(__file__).resolve().parents[2]/'.runtime/bge-zh'
shared=Path(os.getenv('LOCALAPPDATA') or Path.home()/'.cache')/'ECFL'/'models'/'bge-zh'
if shared.is_dir() and not ROOT.is_dir():
    ROOT=shared
FILES={'onnx/model_quantized.onnx':'15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc',
       'tokenizer.json':'48cea5d44424912a6fd1ea647bf4fe50b55ab8b1e5879c3275f80e339e8fae26'}
MODEL='BGE-small-zh-v1.5 · INT8'
lock=threading.Lock()

def valid(path,expected):
    if not path.is_file():return False
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()==expected

@lru_cache(maxsize=1)
def load():
    for name,checksum in FILES.items():
        if not valid(ROOT/Path(name).name,checksum):raise ValueError('model unavailable')
    import onnxruntime as ort
    from tokenizers import Tokenizer
    options=ort.SessionOptions()
    options.intra_op_num_threads=2
    options.inter_op_num_threads=1
    t=Tokenizer.from_file(str(ROOT/'tokenizer.json'))
    t.enable_truncation(max_length=128)
    t.enable_padding()
    return t,ort.InferenceSession(str(ROOT/'model_quantized.onnx'),options,providers=['CPUExecutionProvider'])

def encode(texts):
    import numpy as np
    t,session=load()
    output=[]
    for i in range(0,len(texts),12):
        batch=t.encode_batch(texts[i:i+12])
        args={k:np.array([getattr(x,v) for x in batch],dtype=np.int64)
              for k,v in [('input_ids','ids'),('attention_mask','attention_mask'),('token_type_ids','type_ids')]}
        x=session.run(None,args)[0][:,0,:].copy()
        output.append(x/np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-12))
    return np.concatenate(output)

@lru_cache(maxsize=2)
def index(catalog):
    return encode(list(catalog))

def rank(question,catalog):
    with lock:
        vectors=index(tuple(catalog))
        sims=vectors@encode([question])[0]
        return [catalog[i] for i in sims.argsort()[::-1][:4]]

if __name__=='__main__':
    import urllib.request
    ROOT.mkdir(exist_ok=True,parents=True)
    for name,checksum in FILES.items():
        dest=ROOT/Path(name).name
        if valid(dest,checksum):continue
        for base in ['https://modelscope.cn/models/Xenova/bge-small-zh-v1.5/resolve/master/',
                     'https://hf-mirror.com/Xenova/bge-small-zh-v1.5/resolve/main/']:
            try:
                with urllib.request.urlopen(base+name,timeout=60) as response:data=response.read()
                if hashlib.sha256(data).hexdigest()!=checksum:continue
                part=dest.with_suffix('.part')
                part.write_bytes(data)
                part.replace(dest)
                break
            except OSError:continue
        if not valid(dest,checksum):raise RuntimeError('Cannot verify '+name)
    print(MODEL,'ready')
