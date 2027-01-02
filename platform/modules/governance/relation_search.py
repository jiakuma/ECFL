"""Patient-local retrieval. Never infer a lesion diagnosis from a report-level link."""
from collections import defaultdict
from datetime import date
import json
import re
from . import documents, intake
from .ownership import clean

TYPES = {
    ('内镜', '内镜关键帧'): '检查图片',
    ('内镜', '取材记录'): '检查取材', ('内镜', '病理申请单'): '检查送检',
    ('取材记录', '病理申请单'): '取材送检', ('取材记录', '病理'): '取材病理',
    ('病理申请单', '病理'): '送检病理', ('内镜', '病理'): '检查病理',
    ('病理', '补充报告'): '病理补充'
}
BRIDGES = {'取材记录','病理申请单'}
LABELS = {'检查号':'检查','检查编号':'检查','胃镜号':'检查','内镜号':'检查','取材检查号':'检查',
          '申请单号':'申请','申请号':'申请','标本号':'标本','取材号':'取材','病理号':'病理'}
NUMBER = re.compile(r'(取材检查号|检查编号|检查号|胃镜号|内镜号|申请单号|申请号|标本号|取材号|病理号)[ \t]*[:：]?[ \t]*([a-zA-Z0-9_-]{1,80})')
DAY = re.compile(r'(检查|拍摄|采集|取材|送检|接收|报告|签发|申请)(?:日期|时间)[ \t]*[:：]?[ \t]*(\d{4}[-年./]\d{1,2}[-月./]\d{1,2})')
SITE = re.compile(r'距门齿\s*(\d+(?:\.\d+)?)\s*(?:cm|厘米)|食管[上中下]段|胃窦|贲门',re.I)
SAMPLE = re.compile(r'取材号\s+\S+\s+([\w-]+)\s+([A-Z](?:、[A-Z])*)\s+活检')
BAD = {'UNKNOWN','NULL','NONE','NA','N/A','-'}

def inspect(row):
    doc=json.loads(row['document'])
    meta=json.loads(row['evidence'] or '{}')
    kind=intake.ALIASES.get(row['kind'],row['kind'])
    ids=defaultdict(dict)
    days={}
    objects=[dict(kind='文件',label=row['filename'],line=0,text='')]
    passages=[]
    mixed=False
    frames=[]
    study=series=''

    def number(k,v,loc):
        value=clean(v)
        if value and value not in BAD and value.strip('0-'):
            if loc=='meta.accession' or value not in ids[k]:
                ids[k][value]=dict(raw=str(v),location=loc)

    def day(k,v,loc):
        try:
            d=date(*map(int,re.split('[-年./月]',str(v)[:10].rstrip('日'))))
            days.setdefault(k,(d,loc))
        except (ValueError,TypeError):
            pass

    text=documents.projection(doc)[0]
    for i,line in enumerate(text.splitlines(),1):
        loc=f'L{i}'
        for m in NUMBER.finditer(line):
            if not re.search(r'既往|上次|历史|原病理',line[:m.start()][-8:]):
                number(LABELS[m[1]],m[2],loc)
        for m in DAY.finditer(line):
            day(m[1],m[2],loc)
        if re.search('混合取材|混装|混瓶|合并送检|混合送检',line):
            mixed=True
        if re.search('食管|距门齿|活检|胃窦|病变|鳞癌|上皮内瘤变|隆起|凹陷',line):
            passages.append((i,line[:120]))
        def add(k,label):
            objects.append(dict(kind=k,label=label,line=i,text=line[:300]))
        if kind=='内镜':
            for m in re.finditer(r'病灶\s*([A-Z0-9]+)\s*[:：]',line):
                add('病灶',m[1])
            for m in re.finditer(r'([A-Z0-9]+)\s*对应\s*F(\d+)(?:\s*[-–至~]\s*F?(\d+))?',line):
                if len(m[2])<=8 and len(m[3] or '')<=8:
                    frames.append((m[1],int(m[2]),int(m[3] or m[2]),i,m[0]))
        if kind in BRIDGES or kind in ('病理','补充报告'):
            for m in re.finditer(r'标本号\s*[:：]?\s*([a-zA-Z0-9_-]+)',line):
                add('标本',clean(m[1]))
            if m:=SAMPLE.search(line):
                add('标本',clean(m[1]))
                number('标本',m[1],loc)
                mixed |= '、' in m[2]
            if kind not in BRIDGES and (m:=re.search(r'(?:病理诊断|补充意见)\s*[:：]\s*(.+)',line)):
                add('病理结果',m[1][:100])
    for k,v in [('检查','accession'),('申请','request'),('病理','pathology'),('标本','specimen'),('取材','collection')]:
        number(k,meta.get(v),'meta.'+v)
    number('检查',meta.get('parent'),'meta.parent')
    if meta.get('when'):
        day('取材' if kind in ('病理','取材记录','病理申请单') else '检查',meta['when'],'meta.when')
    if meta.get('day'):day('报告',meta['day'],'meta.day')
    if doc['file_type']=='dcm':
        def tag(k):
            return (doc['content'].get(k,{}).get('Value') or [''])[0]
        number('检查',tag('00080050'),'00080050')
        study=str(tag('0020000D') or '')
        series=str(tag('0020000E') or '')
        number('UID',tag('0020000D'),'0020000D')
        if v:=tag('00080020'):
            day('检查',f'{v[:4]}-{v[4:6]}-{v[6:8]}','00080020')
    frame=re.fullmatch(r'F(\d{1,8})',clean(meta.get('frame')))
    for obj in objects:obj['material']=row['id']
    return dict(mid=row['id'],kind=kind,ids=ids,days=days,objects=objects,mixed=mixed,study=study,series=series,
                target=clean(meta.get('target')),
                frames=frames,frame=int(frame[1]) if frame else None,
                scope=(clean(meta.get('system')),clean(meta.get('issuer'))),
                passages=passages,ocr=doc['file_type'] in ('jpg','jpeg','png') or
                (doc['file_type']=='pdf' and any('ocr' in p for p in doc['content']['pages'])))


def date_clue(a,b):
    def first(f,keys):
        for k in keys:
            if k in f['days']:return (k,*f['days'][k])
    x=first(a,('检查','取材','采集','送检','申请','报告','签发'))
    y=first(b,('取材','采集','拍摄','检查','送检','接收','申请','报告','签发'))
    if not x or not y:return None
    gap=(y[1]-x[1]).days
    if b['kind'] in ('内镜关键帧','CT 切片'):windows=[1]
    elif b['kind'] in BRIDGES or y[0] in ('取材','采集','检查'):windows=[3,7]
    else:windows=[7,30,60]
    window=next((n for n in windows if -min(n,3)<=gap<=n),None)
    def source(t):return [t[0],t[1].isoformat(),t[2]]
    return dict(days=gap,window=window,left=source(x),right=source(y))


def direct(a,b):
    hits=[]
    conflicts=[]
    for k in sorted(a['ids'].keys() & b['ids'].keys()):
        x,y=a['ids'][k],b['ids'][k]
        if not x.keys() & y.keys():
            conflicts.append(k+'编号不一致')
        for num in sorted(x.keys() & y.keys()):
            hits.append(dict(type=k,value=num,left=x[num],right=y[num]))
    if any(a1 and b1 and a1!=b1 for a1,b1 in zip(a['scope'],b['scope'])) and hits:
        conflicts.append('编号来源不同')
    if any(h['type']=='标本' and len(h['value'])<=3 for h in hits) and not any(
            h['type'] in ('申请','病理','取材') for h in hits):
        conflicts.append('局部标本号缺少业务范围')
    return hits,conflicts


def semantic_scores(files):
    parts=[(f['mid'],line,text) for f in files for line,text in f['passages'][:12]]
    if not parts:return None,'无可用片段'
    try:
        from ..assistant import semantic
        with semantic.lock:
            vectors=semantic.encode([p[2] for p in parts])
    except (ImportError,OSError,ValueError,RuntimeError):
        return None,'模型不可用'
    index=defaultdict(list)
    for i,(mid,_,_) in enumerate(parts):index[mid].append(i)
    def score(a,b):
        x,y=index[a],index[b]
        if not x or not y:return
        sims=vectors[x]@vectors[y].T
        i,j=divmod(int(sims.argmax()),len(y))
        if sims[i,j]>=.75:
            return dict(score=round(float(sims[i,j]),4),left=parts[x[i]][1:],right=parts[y[j]][1:])
    return score,semantic.MODEL


def analyze(files,semantic):
    groups=defaultdict(list)
    for f in files:groups[f['kind']].append(f)
    candidates=[]
    bridges=groups['取材记录']+groups['病理申请单']
    score,model=semantic_scores(files) if semantic else (None,'未启用')
    examinations={f['mid']:f.get('examination') for f in files}

    def emit(x,y,kind,proof,issues,auto=False):
        rank=100*bool(proof.get('numbers'))+70*bool(proof.get('via'))
        if proof.get('date',{}).get('window'):rank+=max(1,40-abs(proof['date']['days']))
        rank+=round(30*proof.get('semantic',{}).get('score',0))
        same=examinations.get(x['material']) and examinations.get(x['material'])==examinations.get(y['material'])
        blocking=[issue for issue in issues if not same or issue not in ('编号来源不同','日期超出窗口')]
        candidates.append((x,y,kind,proof,issues,rank,auto and not blocking))

    for (left,right),kind in TYPES.items():
        for a in groups[left]:
            for b in groups[right]:
                hits,issues=direct(a,b)
                same=bool(a.get('examination') and a.get('examination')==b.get('examination'))
                if same:issues=[issue for issue in issues if issue!='编号来源不同']
                proof={}
                if hits:proof['numbers']=hits
                if dt:=date_clue(a,b):
                    if dt['window']:proof['date']=dt
                    else:issues.append('日期超出窗口')
                if kind=='检查病理':
                    for bridge in bridges:
                        u,first_issues=direct(a,bridge)
                        v,last_issues=direct(bridge,b)
                        if any(h['type']=='检查' for h in u) and any(h['type'] in ('申请','取材','标本') for h in v):
                            proof.setdefault('via',[]).append(dict(material=bridge['mid'],first=u,second=v))
                            issues.extend(first_issues+last_issues)
                            if bridge['mixed']:issues.append('中间记录涉及混合取材')
                if score and not hits and not proof.get('via') and (s:=score(a['mid'],b['mid'])):
                    proof['semantic']=s
                if not proof:continue
                if not hits and not proof.get('via'):continue
                if not proof.get('date') and dt:proof['date']=dt
                if a['mixed'] or b['mixed']:proof['mixed']=True
                if kind not in ('检查图片','检查取材','检查送检','检查病理'):
                    emit(a['objects'][0],b['objects'][0],kind,proof,issues)
                if left!='内镜':continue
                for lesion in a['objects'][1:]:
                    if right=='内镜关键帧' and b['frame'] is not None:
                        for label,start,end,line,quote in a['frames']:
                            if label==lesion['label'] and start<=b['frame']<=end:
                                mapping_issues=list(issues)
                                unique={label for label,start,end,*_ in a['frames'] if start<=b['frame']<=end}
                                if len(unique)!=1:mapping_issues.append('图片帧号对应多个病灶')
                                if b['target'] and b['target']!=lesion['label']:mapping_issues.append('图像病灶标记与报告不一致')
                                emit(lesion,b['objects'][0],'病灶图片',
                                     dict(proof,frame=b['frame'],line=line,quote=quote),mapping_issues,same)
                                break
                    sites={clean(m[0]) for m in SITE.finditer(lesion['text'])}
                    for sample in b['objects'][1:]:
                        if sample['kind']!='标本':continue
                        desc=sample['text']
                        explicit=False
                        if m:=SAMPLE.search(desc):
                            if lesion['label'] not in m[2].split('、'):continue
                            explicit=True
                        elif not sites.intersection(clean(t[0]) for t in SITE.finditer(desc)):
                            continue
                        mapping=dict(proof,quote=desc,mixed=b['mixed'])
                        emit(lesion,sample,'病灶标本',mapping,issues,same and explicit)
    for f in groups['病理']+groups['补充报告']:
        samples=list({id(o.get('canonical',o)):o for o in f['objects'] if o['kind']=='标本'}.values())
        results=[o for o in f['objects'] if o['kind']=='病理结果']
        for sample in samples:
            for result in results:
                if len(samples)>1:continue
                issues=['病理结果有多项，需核对对应段落'] if len(results)>1 else []
                emit(sample,result,'标本结果',dict(lines=[sample['line'],result['line']],mixed=f['mixed']),
                     issues,len(results)==1)
    return candidates,model
