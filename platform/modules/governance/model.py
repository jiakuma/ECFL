"""Opt-in local OpenAI-compatible inference. No external endpoint, raw text or images."""
import json,os
import httpx
from urllib.parse import urlsplit

LABELS={'病理诊断','检查结论','影像诊断','取材部位','治疗方案','内镜所见','随访结论'}

def suggestions(masked):
    name=os.getenv('ECFL_LOCAL_MODEL')
    if not name or not masked:return []
    url=os.getenv('ECFL_LOCAL_ENDPOINT','http://127.0.0.1:11434/v1/chat/completions')
    parts=urlsplit(url)
    if parts.hostname not in ('127.0.0.1','::1') or parts.scheme!='http' or parts.username:
        raise ValueError('Only loopback inference is available')
    lines=masked.splitlines()[:200]
    source='\n'.join(str(i+1)+' '+t for i,t in enumerate(lines))[:12000]
    prompt='从病历逐字引用字段，不推断。只返回 JSON 数组，每项为 key、value、line（整数行号）。允许字段为'+','.join(sorted(LABELS))
    res=httpx.post(url,trust_env=False,follow_redirects=False,timeout=45,json={
        'model':name,'temperature':0,'max_tokens':1000,'messages':[{'role':'system','content':prompt},{'role':'user','content':source}]})
    res.raise_for_status()
    data=json.loads(res.json()['choices'][0]['message']['content'])
    found=[]
    for item in data[:20]:
        k,v,i=item['key'],item['value'],item['line']
        if k in LABELS and isinstance(i,int) and 0<i<=len(lines) and 1<=len(v)<=300 and v in lines[i-1] and '[隐藏]' not in v:
            found.append((k,v,'L'+str(i)))
    return found
