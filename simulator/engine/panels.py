"""Laboratory panels for software testing only. Values and intervals are synthetic."""
from copy import deepcopy
from datetime import datetime,timedelta
from pathlib import Path
import json
from .facts import rng

DICT=json.loads(Path(__file__).with_name('lab_dictionary.json').read_text('utf8'))
GROUPS={
 'CBC':('血常规（五分类）','EDTA-K2 抗凝全血','流式细胞术 / 电阻抗法',48),
 'BIO':('生化组合 · 肝肾功能及电解质','血清','速率法 / 比色法 / 离子选择电极法',108),
 'COAG':('凝血功能组合','枸橼酸钠抗凝血浆','凝固法 / 免疫比浊法',78),
 'TUM':('肿瘤标志物组合','血清','化学发光免疫分析',219)}
ALIASES={'HGB':'血色素','GLU':'葡萄糖（空腹）','WBC':'白细胞总数','PLT':'血小板','NEUT#':'中性粒绝对值','LYM%':'淋巴细胞%','CREA':'肌酐（酶法）','BUN':'尿素氮','SCC':'SCC抗原','ALT':'谷丙转氨酶','AST':'谷草转氨酶'}
ALIASES.pop('BUN')  # Urea and urea nitrogen cannot be interchanged without a conversion.
def fmt(n,d):return f'{n:.{d}f}'

def panel(p,g,event,previous):
    q=rng(p['code'],'baseline',g)
    r=rng(event['id'],'draw')
    male=p['sex']=='男'
    inpatient='-I' in event['visit']
    route=p['truth']['route']
    advanced=route in ('neo','drug','crt','palliative','relapse','lost')
    burden=int(advanced)*q.uniform(.45,1.1)
    post=event['stage']=='随访'
    prior_drugs=any(v['kind']=='治疗记录' and v['when']<event['when'] and '治疗' in v['fields'].get('治疗方式','') for v in p['events'])
    rows=[]
    def sample(mu,sd,noise,lo=0.01):
        return max(lo,q.gauss(mu,sd)+r.gauss(0,noise))
    def add(k,v,low,high,d=2,method='',raw=None):
        item=DICT[k];name=item['name'].split('::')[-1]
        if p['org']=='H02':name=ALIASES.get(k,name)
        if p['org']=='H03' and k in ('SCC','FERR','CEA','CYFRA21-1'):name+='（发光法）'
        text=fmt(v,d)
        nv=float(text)
        flag='↓' if low is not None and nv<low else '↑' if high is not None and nv>high else ''
        if raw is not None:
            text=raw;flag='' if raw.startswith('<') else '复查'
        prev=previous.get(k,{})
        unit=item['unit']
        printed=unit.replace('10^','×10^').replace('µ','μ') if p['org']=='H02' else unit
        if p['org']=='H03' and k=='HGB' and raw is None:
            text=fmt(nv/10,1);low/=10;high/=10;printed='g/dL'
        row={'英文简称':k,'标准字段':item['name'],'结果':fmt(v,d) if raw is None else raw,'单位':unit,
             '参考下限':str(low*10 if printed=='g/dL' else low) if low is not None else '',
             '参考上限':str(high*10 if printed=='g/dL' else high) if high is not None else '',
             '异常标记':flag,'打印名称':name,'原始结果':text,'原始单位':printed,
             '原始范围':(f'{low:g}–{high:g}' if low is not None else f'≤{high:g}'),
             '方法':method,'上次结果':prev.get('raw',''),'上次日期':prev.get('day','')}
        if low is not None and printed=='g/dL':row['原始范围']=f'{low:.1f}–{high:.1f}'
        rows.append(row)
        if flag!='复查':previous[k]=dict(raw=text,day=event['when'][:10])
    if g=='CBC':
        wbc=round(sample(6.3-1.25*prior_drugs,1.1,.7,2.1),2)
        add('WBC',wbc,3.5,9.5)
        n=round(min(82,max(41,sample(58+7*burden,5,3))),1)
        mo=round(min(11,sample(6.3,1.1,.8)),1)
        eo=round(min(4,sample(2,.7,.6)),1)
        ba=round(min(1.3,sample(.4,.2,.1)),1)
        diffs=zip(['NEUT','LYM','MONO','EO','BASO'],[n,round(100-n-mo-eo-ba,1),mo,eo,ba],
                  [(40,75),(20,50),(3,10),(.4,8),(0,1)],[(1.8,6.3),(1.1,3.2),(.1,.6),(.02,.52),(0,.06)])
        classes=list(diffs)
        for code,pct,ref,_ in classes:add(code+'%',pct,*ref,1)
        for code,pct,_,ref in classes:add(code+'#',wbc*pct/100,*ref)
        rbc=round(sample((4.85 if male else 4.42)-.49*burden-.15*inpatient,.28,.14,2.7),2)
        mcv=round(sample(90-4*burden,3,.9,68),1)
        hct=rbc*mcv/10
        hb=round(hct*sample(3.33,.065,.046))
        add('RBC',rbc,*((4.3,5.8) if male else (3.8,5.1)))
        add('HGB',hb,*((130,175) if male else (115,150)),0,'SLS法')
        add('HCT',hct,*((40,50) if male else (35,45)),1)
        add('MCV',mcv,82,100,1)
        add('MCH',hb/rbc,27,34,1);add('MCHC',hb*100/hct,316,354,0)
        add('RDW-CV',sample(12.8+burden,.65,.35),11,16,1)
        plt=round(sample(226+18*burden-28*prior_drugs,40,21,74))
        mpv=round(sample(10.2,.84,.36),1)
        add('PLT',plt,125,350,0);add('MPV',mpv,7,13,1)
        add('PDW',sample(13,1.7,.75),9,17,1)
        add('PCT',plt*mpv/10000,.108,.282,3)
        add('P-LCR',sample(28,5,2.4),13,43,1)
    if g=='BIO':
        add('ALT',sample(24,10,5,5),7,40,0,'速率法')
        add('AST',sample(22,7,4,6),13,35,0,'速率法')
        add('TBIL',sample(13,4,2,2),5,21,1,'重氮法')
        add('ALB',sample(43-5*burden,2.7,1.6),40,55,1,'溴甲酚绿法')
        add('BUN',sample(5.6,1.2,.7,1.7),3.1,8.8,2,'酶法')
        add('CREA',sample(79 if male else 63,12,5,34),*(((57,97) if male else (41,73))),0,'酶法')
        add('UA',sample(332 if male else 257,65,25,95),*((208,428) if male else (155,357)),0,'尿酸酶法')
        add('GLU',sample(7.1 if p['baseline']['既往史']=='糖尿病' else 5.3,.57,.43,3.4),3.9,6.1,2,'己糖激酶法')
        add('NA',sample(140,1.8,1.2),137,147,1,'电极法')
        add('K',sample(4.1,.23,.21),3.5,5.3,2,'电极法','标本溶血' if r.random()<.055 else None)
    if g=='COAG':
        pt=round(sample(12.2,.72,.45),1)
        add('PT',pt,10,14,1);add('INR',(pt/12.0)**1.04,.85,1.15)
        add('APTT',sample(30,3,1.5),25,37,1);add('TT',sample(16,1.2,.7),14,21,1)
        add('FIB',sample(3.05+.9*burden,.44,.25),2,4)
        add('D-D',sample(.33+.34*burden,.19,.13,.06),None,.5,2,'免疫比浊法')
    if g=='TUM':
        for k,mu,sd,limit in [('CEA',2.3,1.1,5),('SCC',.9,.43,1.5 if p['org']!='H03' else 2.0),
                              ('CYFRA21-1',2.1,.9,3.3),('CA19-9',13,9,37),('CA72-4',3.2,2,6.9),('AFP',3.4,1.5,7),('NSE',11,2.8,16.3)]:
            v=sample(mu,sd,sd*.39)
            if k in ('SCC','CYFRA21-1'):v+=burden*(.75 if post else 1.64)
            add(k,v,None,limit,2,'化学发光法','<0.10' if v<.10 else None)
        add('FERR',sample(130,52,15,8),* ((30,400) if male else (13,150)),1,'化学发光法')
    return rows

def dt(t,m):return (datetime.fromisoformat(t)+timedelta(minutes=m)).isoformat(timespec='minutes')
def expand(p):
    out=[];previous={}
    for e in p['events']:
        if e['kind']!='检验':
            out.append(e);continue
        groups=['CBC','BIO']
        if e['stage']=='治疗' or (e['stage']=='诊断' and p['org']=='H03'):groups.append('COAG')
        if e['stage'] in ('早筛','诊断') or (e['stage']=='随访' and p['truth']['route'] not in ('benign','highrisk','low')):
            groups.append('TUM')
        r=rng(e['id'],'sample')
        collected=dt(e['when'],r.randint(36,75))
        for j,g in enumerate(groups):
            name,material,platform,delay=GROUPS[g]
            ev=deepcopy(e)
            ev.update(id=e['id']+'-'+g,when=dt(collected,j),panel=g,title=name,
                      material=material,method=platform,received=dt(collected,12+j+r.randrange(15)))
            ev['signed']=dt(ev['received'],delay+r.randrange(24))
            ev['available']=dt(ev['signed'],r.randint(1,32))
            ev['labs']=panel(p,g,ev,previous)
            out.append(ev)
    p['events']=sorted(out,key=lambda e:(e['when'],e['id']))
