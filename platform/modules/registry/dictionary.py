"""Versioned mappings. Patterns operate only on the stated field or document."""
import json,re
from pathlib import Path

def initial():
    spec=[]
    def add(code,label,group,kind,key,pattern='',required=True,unit='',lab=''):
        spec.append(dict(code=code,label=label,group=group,kind=kind,key=key,pattern=pattern,
                         required=required,unit=unit,lab=lab,enabled=True))
    for code,label,key,pattern in [
        ('risk','筛查风险','筛查风险',r'^([^。；;]+)'),
        ('history','既往史','既往史',r'^([^。]+)'),
        ('family','一级亲属肿瘤史','既往史',r'一级亲属肿瘤史[:：]([^。;；]+)'),
        ('smoke','吸烟史','吸烟史',r'^([^,，;；。]+)'),
        ('pack','累计包年','吸烟史',r'累计包年[:：]([^;；。]+)'),
        ('alcohol','饮酒','吸烟史',r'饮酒[:：]([^。;；]+)'),
        ('hot','烫食习惯','吸烟史',r'烫食习惯[:：]([^,，。]+)'),
        ('reflux','反流症状','吸烟史',r'反流症状[:：]([^。]+)')]:
        add(code,label,'筛查与病史','问卷',key,pattern)
    add('scope','内镜诊断','检查与分期','内镜','内镜诊断')
    add('ct','影像诊断','检查与分期','CT','影像诊断')
    add('dx','诊断意见','检查与分期','诊断','诊断意见')
    add('ctnm','临床分期','检查与分期','诊断','临床分期',r'^([cy]?c?T[\da-z]+N[\da-z]+M[\da-z]+)')
    add('sample','标本类型','病理','病理','标本类型')
    add('site','取材部位','病理','病理','取材部位')
    add('path','病理诊断','病理','病理','病理诊断')
    add('ptnm','病理分期','病理','病理','病理分期',r'^([yp]+T[\da-z]+(?:N[\da-z]+)?(?:M[\da-z]+)?)',False)
    add('extra','病理补充意见','病理','补充报告','补充意见')
    add('operation','手术名称','治疗与住院','手术','正文',r'手术名称[】\s:：]+([^\n]+)')
    add('therapy','治疗方式','治疗与住院','治疗记录','正文',r'本次完成([^，。\n]+?)相关处置')
    add('cycle','治疗周期号','治疗与住院','治疗记录','正文',r'第\s*(\d+)\s*(?:个)?周期')
    add('discharge','出院诊断','治疗与住院','出院','出院诊断')
    add('stay','住院天数','治疗与住院','出院','住院天数',r'^(\d+)天',True,'天')
    for code,label in [('recurrence','复发状态'),('response','疗效评价'),('alive','生存状态'),('met','转移状态')]:
        add(code,label,'随访与结局','随访','复发状态',(r'^' if code=='recurrence' else label+r'[:：]')+r'([^。;；]+)')
    add('last','末次确认存活日期','随访与结局','结局记录','末次确认存活日期',r'(\d{4}-\d\d-\d\d)',False)
    add('death','死亡日期','随访与结局','结局记录','死亡日期',r'(\d{4}-\d\d-\d\d)',False)
    for lab,f in json.loads(Path(__file__).with_name('labs_v1.json').read_text('utf8')).items():
        add('lab_'+lab,f['name'].split('::')[-1],'检验','检验',f['name'],'',True,f['unit'],lab)
    return spec

def matches(f,d):
    if d['lab']:return f.get('code')==d['lab']
    key=re.sub(r'^(?:【[^】]+】|\d+[.、]\s*)','',f['key'])
    return key==d['key'] or (d['key'] in ('临床分期','死亡日期') and key.endswith('。'+d['key']) or
                              d['key']=='死亡日期' and key.endswith(',死亡日期'))

def extract(d,r):
    fields=r['fields']
    matches_=[(i,f) for i,f in enumerate(fields) if matches(f,d)]
    if not matches_ and d['code']=='ctnm':
        for i,f in enumerate(fields):
            if f['key']=='诊断意见' and '不作浸润癌临床分期' in f['value']:
                yield dict(index=i,value='不适用',raw=f['value'],source=f.get('source','诊断意见'),
                           state='不适用',unit='',problem=False)
                return
    if not matches_ and d['code']=='scope':
        text=r.get('source_text','')
        hit=re.search(r'内\s*镜\s*诊\s*断[】\s:：]*(.{3,600}?)(?=\n\s*(?:报\s*告\s*医|审\s*核\s*医|建\s*议|医\s*师|SIM))',text,re.S)
        if hit:
            raw=hit[1].strip()
            value=re.sub(r'(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])','',raw)
            yield dict(index=-1,value=value,raw=raw,source='OCR L'+str(text.count('\n',0,hit.start())+1),
                       state='候选',unit='',problem=True)
            return
    if d['lab'] and not matches_:return
    if d['code']=='cycle' and '射频消融' in r.get('source_text',''):return
    if d['key']=='正文':
        text=r.get('source_text','')
        hit=re.search(d['pattern'],text)
        matches_=[(-1,dict(value=hit[0],source='正文 L'+str(text.count('\n',0,hit.start())+1)))] if hit else []
    for idx,f in matches_ or [(-1,{})]:
        raw=str(f.get('value','')).strip()
        hit=re.search(d['pattern'],raw) if d['pattern'] else None
        value=(hit[1].strip() if hit else '') if d['pattern'] else raw
        state='有值'
        if not value:state='缺失'
        elif value in ('未采集','未记录','未询问'):state='未采集'
        elif value in ('未查','未做','未行','未检测'):state='未做'
        elif value in ('不适用','无需'):state='不适用'
        elif value in ('未知','不详','未核实','待评估','待定','不清楚'):state='未知'
        elif d['lab']:
            if f.get('unit','')!=d['unit']:state='单位不符'
            elif not re.fullmatch(r'[+-]?\d+(?:\.\d+)?',value):state='非定量'
        elif d['key']=='正文':state='候选'
        if len(matches_)>1:state='重复'
        problem=state in ('重复','候选','单位不符','非定量') or (d['required'] and state in ('未知','缺失','未采集','未做'))
        yield dict(index=idx,value=value,raw=raw,source=f.get('source','报告原件'),state=state,
                   unit=f.get('unit','') if d['lab'] else d['unit'],problem=problem)
