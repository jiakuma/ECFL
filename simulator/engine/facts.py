"""Deterministic software fixtures, never clinical prediction or care protocols."""
from datetime import date, datetime, timedelta
from random import Random
import hashlib

HOSPITALS={'H01':'仿真一院','H02':'仿真二院','H03':'仿真三院'}
ROUTES={
 'normal':'筛查阴性','benign':'良性病变','highrisk':'高危复查阴性','low':'低级别病变随访',
 'esd':'内镜切除','rfa':'射频消融','surgery':'直接根治手术','neo':'新辅助治疗后手术',
 'drug':'单独药物治疗','crt':'同步放化疗','palliative':'姑息治疗','relapse':'术后复发再治疗',
 'lost':'失访','transfer':'外院转诊','late':'初筛阴性后确诊','repeat':'重复取材与补充报告'}
LABELS={'normal':'阴性','benign':'良性','highrisk':'阴性','low':'LGIN','esd':'T1a','rfa':'HGIN',
        'surgery':'T1b','neo':'浸润癌','drug':'浸润癌','crt':'浸润癌','palliative':'浸润癌',
        'relapse':'浸润癌','lost':'浸润癌','transfer':'浸润癌','late':'T1a','repeat':'HGIN'}
LABS=[
 ('HGB','血常规::血红蛋白','g/L',138,13,110,165),
 ('WBC','血常规::白细胞计数','10^9/L',6.4,1.5,3.5,9.5),
 ('PLT','血常规::血小板计数','10^9/L',210,43,125,350),
 ('ALB','检验::白蛋白','g/L',42,4,35,52),
 ('GLU','生化::空腹血糖','mmol/L',5.5,1,3.9,6.1),
 ('CEA','肿瘤标志物::癌胚抗原','ng/mL',3.2,1.6,0,5),
 ('SCC','肿瘤标志物::鳞状细胞癌抗原','ng/mL',1.1,.6,0,1.5)]
def rng(seed,*args):
    return Random(hashlib.sha256('|'.join(map(str,(seed,*args))).encode()).digest())

def scenario(seed,i,choices):
    block,off=divmod(i,len(choices))
    order=list(choices)
    rng(seed,'routes',block).shuffle(order)
    return order[off]

def person(seed,i,route):
    r=rng(seed,'person',i)
    org=list(HOSPITALS)[i%3]
    code=f'SIM-{seed:06d}-{i+1:06d}'
    name=r.choice('赵钱孙李周吴郑王冯陈刘杨何徐黄林许邓蒋朱张高马宋')+r.choice('文建明华浩慧晓静安子立志宇清亦欣')+r.choice('伟军红东川然华梅婷林恒安杰峰芳敏')
    start=datetime(2020,1,1,8)+timedelta(days=r.randrange(1200))
    age=r.randint(41,79)
    born=date(start.year-age,r.randint(1,12),r.randint(1,28))
    sex=r.choice(['男','女'])
    smoke=r.choice(['从不','既往','目前','未采集','未知'])
    pack=None if smoke in ('未知','未采集') else (0 if smoke=='从不' else r.randint(3,40))
    baseline={'吸烟史':smoke,'吸烟包年':str(pack) if pack is not None else smoke,
              '饮酒史':r.choice(['从不','偶尔','经常','已戒','未知']),
              '一级亲属肿瘤史':r.choice(['否认','有','未知','未采集']),
              '既往史':r.choice(['无特殊','高血压','糖尿病','未采集']),
              '身高cm':str(r.randint(151,185)),'体重kg':str(r.randint(47,90)),
              '烫食习惯':r.choice(['有','无','未采集']),'反流症状':r.choice(['有','无','未知'])}
    population={'org':org,'code':code,'name':name,'sex':sex,'born':born.isoformat(),'baseline':baseline}
    events=[];visits={}; specimens=[]; stays=[];outcomes=[]
    def stamp(day,h=0):return (start+timedelta(days=day,hours=h)).isoformat(timespec='minutes')
    def add(kind,day,fields,stage,delay=2,*,hour=0,visit=None,parent='',**extra):
        visit=visit or f'{code}-V{day:04d}'
        visits.setdefault(visit,stamp(day))
        key=f'{code}-E{len(events)+1:03d}'
        ev=dict(id=key,visit=visit,kind=kind,stage=stage,when=stamp(day,hour),signed=stamp(day,hour+delay),
                available=stamp(day,hour+delay+r.choice([0,1,2,4])),fields=fields,parent=parent,**extra)
        events.append(ev)
        return key
    def lab(day,stage,visit=None):
        rows=[]
        for short,title,unit,mu,sd,low,high in LABS:
            v=round(max(.1,r.gauss(mu,sd)),2)
            rows.append({'英文简称':short,'标准字段':title,'结果':str(v),'单位':unit,
                         '参考下限':str(low),'参考上限':str(high),'异常标记':'↑' if v>high else '↓' if v<low else ''})
        add('检验',day,{},stage,3,visit=visit,labs=rows)
    def scope(day,stage,summary):
        return add('内镜',day,{'检查部位':'食管','内镜所见':summary},stage,2,hour=1)
    def tissue(day,source,kind,summary,stage,hour=3,visit=None):
        sid=f'{code}-S{len(specimens)+1:02d}'
        fields={'标本号':sid,'标本类型':kind,'取材部位':'食管中段','病理诊断':summary}
        key=add('病理',day,fields,stage,72,hour=hour,visit=visit,parent=source,specimen=sid)
        specimens.append(dict(id=sid,source=source,report=key))
        return key
    def ct(day,stage,summary):
        return add('CT',day,{'检查部位':'胸部','检查结论':summary},stage,5,hour=1)
    def inpatient(day,operation,duration,summary):
        end=day+duration
        vid=f'{code}-I{len(stays)+1:02d}'
        fields={'入院日期':stamp(day)[:10],'住院号':vid}
        add('入院',day,dict(fields,入院原因=summary),'治疗',visit=vid)
        lab(day,'治疗',vid)
        op=add('手术',day+1,{'手术名称':operation,'住院号':vid},'治疗',hour=2,visit=vid)
        tissue(day+1,op,'内镜切除标本' if operation=='内镜黏膜下剥离术' else '手术切除标本',summary,'治疗',4,vid)
        add('出院',end,dict(fields,出院日期=stamp(end)[:10],住院天数=str(duration),诊疗经过=operation),'治疗',visit=vid)
        stays.append(dict(visit=vid,start=stamp(day)[:10],end=stamp(end)[:10],duration=duration,operation=op))
        return end
    label=LABELS[route]
    negative=route in ('normal','highrisk','benign')
    if route=='transfer':
        add('门诊',0,dict(baseline,就诊来源='外院转诊',外院资料='未提供原件'),'诊断')
    else:
        add('问卷',0,dict(baseline,筛查风险='高危' if route=='highrisk' else '待评估'),'早筛')
    lab(0,'诊断' if route=='transfer' else '早筛')
    day=r.randint(1,5)
    if route=='late':
        scope(day,'早筛','未见明确异常')
        day+=r.randint(190,350)
    desc={'normal':'未见明确异常','highrisk':'未见明确异常','benign':'黏膜炎性改变'}.get(route,'中段局灶黏膜异常')
    scope_id=scope(day,'诊断' if route in ('late','transfer') else '早筛',desc)
    diagnosis={'阴性':'未见明确异常','良性':'慢性炎性改变','LGIN':'低级别上皮内瘤变',
               'HGIN':'高级别上皮内瘤变'}.get(label,'鳞状细胞癌')
    if route=='repeat':
        tissue(day,scope_id,'活检标本','取材不足，待复查','诊断')
        day+=15
        scope_id=scope(day,'诊断',desc)
    if route not in ('normal','highrisk'):
        biopsy=tissue(day,scope_id,'活检标本',diagnosis,'诊断')
        if route=='repeat':
            tissue(day,scope_id,'活检标本','另一取材点未见明确病变','诊断',4)
            add('补充报告',day+5,{'补充意见':'补充染色支持原诊断','标本号':specimens[-2]['id']},'诊断',
                parent=biopsy,specimen=specimens[-2]['id'])
    if not negative and route!='low':
        ct(day+6,'诊断','食管局部管壁增厚' if label=='浸润癌' else '未见明确远处转移征象')
        clinical={'T1a':'cT1aN0M0','T1b':'cT1bN0M0','HGIN':'不适用'}.get(label,'cT3N1M0')
        add('诊断',day+8,{'诊断意见':diagnosis,'临床分期':clinical},'诊断')
    end=day+10
    if route in ('esd','late','repeat','surgery','relapse','neo'):
        if route=='neo':
            for n in range(2):
                add('治疗记录',end,{'治疗方式':'新辅助治疗','周期':str(n+1)},'治疗')
                end+=21
        local=route in ('esd','late','repeat')
        pathology={'esd':'鳞状细胞癌 pT1a','late':'鳞状细胞癌 pT1a','repeat':diagnosis,
                   'neo':'鳞状细胞癌 ypT2N0','surgery':'鳞状细胞癌 pT1bN0','relapse':'鳞状细胞癌 pT3N1'}[route]
        end=inpatient(end,'内镜黏膜下剥离术' if local else '食管癌根治术',r.randint(6,9) if local else r.randint(10,17),pathology)
    elif route in ('drug','crt','rfa','palliative'):
        treatment={'drug':'药物治疗','crt':'同步放化疗','rfa':'射频消融','palliative':'姑息治疗'}[route]
        for k in range(1 if route in ('rfa','palliative') else r.randint(2,4)):
            add('治疗记录',end,{'治疗方式':treatment,'记录序号':str(k+1)},'治疗')
            end+=21
    if route=='normal':
        follow=[]
    elif route in ('lost','transfer','palliative'):
        follow=[45]
    elif route=='relapse':follow=[60,180,365]
    else:follow=sorted(r.sample([42,90,125,186,250,330,420],r.randint(2,4)))
    recurrent=False
    for n,gap in enumerate(follow):
        at=end+gap
        if route in ('drug','crt','neo','surgery','relapse') and n in (0,len(follow)-1):
            ct(at-1,'随访','可疑新发病灶，待复核' if route=='relapse' and n==len(follow)-1 else '复查记录，未见明确新发病灶')
        if route in ('esd','low','highrisk','repeat','rfa','late'):
            scope(at-1,'随访','复查未见明确新发病变')
        if route=='relapse' and n==len(follow)-1:
            sc=scope(at,'随访','吻合口局灶异常')
            tissue(at,sc,'活检标本','吻合口复发','随访')
            at+=5
            recurrent=True
            outcomes.append(dict(type='复发',when=stamp(at)))
        status='已确认' if recurrent else ('未见明确复发' if stays else '不适用')
        response={'drug':'部分缓解','crt':'稳定'}.get(route,'不适用')
        lab(at,'随访')
        add('随访',at,{'复发状态':status,'疗效评价':response,'生存状态':'存活','转移状态':'未核实'},'随访',hour=5)
    last=end+(follow[-1] if follow else 0)
    if recurrent:
        last=inpatient(last+12,'复发病灶切除术',10,'复发性鳞状细胞癌')
    terminal={'lost':'失访','palliative':'死亡','transfer':'转院'}.get(route,'观察截止')
    if terminal in ('失访','死亡','转院'):
        add('结局记录',last+28,{'随访终止原因':terminal,'末次确认存活':stamp(last)[:10]},'随访')
        if terminal=='死亡':last+=28
    last_seen=max(e['when'] for e in events if not (e['kind']=='结局记录' and terminal!='死亡'))
    outcomes.append(dict(type=terminal,when=last_seen,censored=terminal!='死亡'))
    events.sort(key=lambda e:(e['when'],e['id']))
    return dict(**population,visits=visits,events=events,specimens=specimens,stays=stays,
                truth=dict(route=route,label=label,outcomes=outcomes,cutoff=stamp(1),split=r.choice(['训练']*7+['验证']*2+['测试'])))
