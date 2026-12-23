"""Parse the complete supported request. Never silently drop a constraint."""
import re,unicodedata

EXAMPLES=[
 '首次内镜前30天白细胞计数有值且血红蛋白不高于120 g/L的有多少人',
 '首次内镜前30天血红蛋白的平均值是多少',
 '首次内镜前30天有病理报告的有多少人',
 '首次内镜前30天血红蛋白缺失或白细胞计数缺失',
 '首次诊断前90天有病理报告且有CT报告',
 '首次内镜前30天白细胞计数有值，排除有手术报告',
 '哪些字段需要核对',
 '治疗周期号有哪些缺失',
 '有哪些可研究的问题']
ANCHORS='内镜|胃镜|诊断|病理|CT|手术|随访|检验'
OPS={'不高于':'≤','不超过':'≤','小于等于':'≤','至多':'≤','不低于':'≥','大于等于':'≥','至少':'≥',
     '小于':'<','低于':'<','高于':'>','大于':'>','>=':'≥','<=':'≤','>':'>','<':'<','≥':'≥','≤':'≤','等于':'等于','=':'等于'}
def clean(x):
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',x)).upper().strip('?,。!')
def names(fields):
    lookup={}
    for d in fields:
        if not d['enabled']:continue
        for alias in [d['label'],d['lab'],d['key'].split('::')[-1] if d['lab'] else '']:
            if alias:lookup.setdefault(clean(alias),set()).add(d['code'])
    for alias,code in [('白细胞','WBC'),('血色素','HGB'),('血小板','PLT'),('红细胞','RBC'),('癌胚抗原','CEA'),('白蛋白','ALB')]:
        if code in lookup:lookup.setdefault(alias,set()).add('lab_'+code)
    return {k:next(iter(v)) for k,v in lookup.items() if len(v)==1}

def parse(question,spec):
    text=clean(question)
    lookup=names(spec)
    fields={d['code']:d for d in spec}
    text=re.sub(r'^(?:请帮我|帮我|请|我想)?(?:查询|统计一下|统计|看看|查一下|筛选出|找出|查找|筛选)?','',text)
    if text in ('有哪些可研究的问题','推荐研究问题','研究问题','有哪些研究方向','推荐科研问题'):return {'type':'ideas'}
    if text in ('哪些字段需要核对','质量分析','数据质量','待核对字段','有哪些质量问题','哪些字段缺失最多'):
        return dict(type='quality',code='',state='缺失' if '缺失' in text else '')
    m=re.fullmatch(r'(.+?)(?:有多少|有哪些|的)?(缺失|待核对|候选|未采集|未知|非定量)(?:情况|记录|问题)?',text)
    if m and m[1] in lookup:return dict(type='quality',code=lookup[m[1]],state='' if m[2]=='待核对' else m[2])
    m=re.fullmatch(r'(?:首次|第一次|初次)?('+ANCHORS+r')(?:检查|报告)?前(\d{1,4})天(?:内)?[,的]?(.*)',text)
    if not m or not 1<=int(m[2])<=3650:return
    index=m[1].replace('胃镜','内镜')
    rule=dict(name='助手 · 首次'+index+'前'+m[2]+'天',index=index,days=int(m[2]),mode='全部',conditions=[],exclude=[],start='',end='')
    query=re.sub(r'(?:的患者有多少人|的有多少人|的患者有多少|有多少人|的患者|的人数|有几人|共有几人|有多少名患者|有多少患者|有多少例)$','',m[3])
    stat=re.fullmatch(r'(.+?)(?:的)?(平均值|平均数|均值|中位数|最大值|最小值)(?:是多少|为多少)?',query)
    if stat:
        code=lookup.get(stat[1])
        if not code or not fields[code]['lab']:return
        rule['conditions']=[dict(code=code,op='有值',value='')]
        return dict(type='stat',rule=rule,stat=stat[2],code=code)
    parts=re.split(r',?排除',query)
    if len(parts)>2:return
    for i,part in enumerate(parts):
        part=part.replace('并且','且').replace('或者','或').replace('以及','且')
        if '或' in part and ('且' in part or ',' in part):return
        if i and '且' in part:return
        if not i and '或' in part:rule['mode']='任一'
        clauses=re.split('[且或,]',part)
        if len(clauses)>12:return
        for term in clauses:
            cond=None
            event=re.fullmatch(r'(有|无|没有|未见)('+ANCHORS+r'|治疗记录|问卷)(?:检查|报告|记录)?',term)
            if event:
                cond=dict(code=event[2].replace('胃镜','内镜'),op='出现' if event[1]=='有' else '未出现',value='')
            else:
                for alias in sorted(lookup,key=len,reverse=True):
                    code=lookup[alias]
                    if term in (alias+'有值','有'+alias,alias+'非空',alias+'不缺失'):
                        cond=dict(code=code,op='有值',value='')
                    elif term in (alias+'缺失','缺少'+alias,alias+'为空'):
                        cond=dict(code=code,op='缺失',value='')
                    elif term.startswith(alias) and fields[code]['lab']:
                        tail=term[len(alias):]
                        for op in sorted(OPS,key=len,reverse=True):
                            if tail.startswith(op):
                                hit=re.fullmatch(r'(-?\d{1,8}(?:\.\d{1,8})?)(.*)',tail[len(op):])
                                if hit and hit[2] in ('',clean(fields[code]['unit'])):
                                    cond=dict(code=code,op=OPS[op],value=hit[1])
                                break
                    if cond:break
            if not cond:return
            rule['exclude' if i else 'conditions'].append(cond)
    return dict(type='count',rule=rule)
