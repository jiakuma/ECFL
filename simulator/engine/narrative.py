"""Construct dated clinical narratives from shared longitudinal facts."""
from . import diagnoses
from .facts import rng
from .panels import expand,dt

HOSPITALS={'H01':'青岚市第一医院','H02':'澄江大学附属肿瘤医院','H03':'安和区中心医院'}
TITLES={'问卷':'上消化道早筛评估单','门诊':'门诊电子病历','内镜':'电子胃镜检查报告','病理':'病理诊断报告书',
 'CT':'CT 检查报告','补充报告':'病理补充诊断报告','治疗记录':'专科治疗记录','手术':'手术记录',
 '随访':'专病随访记录','诊断':'门诊复诊病历','入院':'入院记录','出院':'出院小结','结局记录':'随访转归登记'}
DEPTS={'内镜':'消化内镜中心','病理':'病理科','补充报告':'病理科','CT':'放射科','问卷':'健康管理中心',
       '手术':'手术部','随访':'随访门诊','结局记录':'随访办公室','检验':'检验医学科'}
def enrich(p):
    expand(p)
    r=rng(p['code'],'history')
    category=p['truth']['label'];route=p['truth']['route']
    site=r.randint(26,30)
    bulky=category=='浸润癌'
    length=r.randint(32,50) if bulky else r.randint(9,22)
    location=f'距门齿 {site} cm 至 {site+length/10:g} cm'
    doc=r.choice(['许澄','林沐','沈知远','陈曼','余嘉禾','郑宁'])
    ctx=dict(cm=site,mm=length,site=location,wall=r.choice(['左侧壁','右侧壁','后壁']),
             width=round(length*r.uniform(.44,.76)),dept='消化内科' if route in ('esd','rfa','late','repeat','low','normal','benign','highrisk') else '胸外科',
             doctor=doc,complaint=r.choice(['进食干硬食物时偶有梗阻感','间断胸骨后不适','吞咽时有异物感']) if bulky else '上消化道筛查后复诊',
             days=r.randint(2,9),allergy=r.choice(['否认食物及药物过敏史','青霉素过敏史，具体反应不详','药物过敏史未详']))
    p['context']=ctx
    p['hospital']=HOSPITALS[p['org']]
    for e in p['events']:
        if e['kind']=='入院':
            # Never reveal surgical pathology in the earlier admission note.
            e['fields']['入院原因']=('吻合口病变复查' if e['visit'].endswith('02') else '食管中段病变，拟进一步治疗')
        make_document(p,e)

def make_document(p,e):
    ctx=p['context']; b=p['baseline'];site=ctx['site'];length=ctx['mm'];width=ctx['width'];wall=ctx['wall']
    route=p['truth']['route']; category=p['truth']['label']; bulky=category=='浸润癌'
    kind=e['kind'];f=e['fields'];r=rng(e['id'],'document')
    past=[a for a in p['events'] if a['available']<=e['when'] and a['id']!=e['id']]
    def last(k):return next((a for a in reversed(past) if a['kind']==k),None)
    op=last('手术');biopsy=last('病理')
    samples=[a for a in past if a['kind']=='病理' and a['parent']==biopsy['parent']] if biopsy else []
    if samples:biopsy=samples[0]
    priorct=last('CT')
    ward=ctx['dept']
    inpatient='-I' in e['visit']
    req=ward if inpatient else {'早筛':'健康管理中心','随访':'随访门诊','治疗':'肿瘤内科'}.get(e['stage'],'消化内科')
    if kind=='治疗记录' and route=='rfa':req='消化内科'
    if kind=='病理' and e['specimen']:
        src=next(x for x in p['events'] if x['id']==e['parent'])
        if src['kind']=='内镜':req='消化内镜中心'
    if kind=='检验':
        e['title']=e['title']+'检验报告单'
    else:e['title']=TITLES[kind]
    seq=int(p['code'].split('-')[-1])
    orderno=f"{e['when'][2:10].replace('-','')}{seq:05d}{int(e['id'].split('-E')[1][:3]):03d}"
    if kind=='检验':orderno+=str(['CBC','BIO','COAG','TUM'].index(e['panel'])+1)
    e.update(requester=req,dept=DEPTS.get(kind,req),accession=orderno,
             bed=(str(1+seq%37).zfill(2)+'床' if inpatient else '—'),
             author=r.choice(['顾林','周淼','李晴','梁思','郑雨桐']),audit=r.choice(['姜明远','秦言','童嘉','周知行']),
             department_code=ward if inpatient else req)
    if kind=='检验':
        e['ordered']=dt(e['when'],-r.randint(11,34))
        return
    sections=[]
    def add(title,body):sections.append([title,body])
    oldhx=f"既往史：{b['既往史']}。{ctx['allergy']}。一级亲属肿瘤史：{b['一级亲属肿瘤史']}。"
    habits=f"吸烟史：{b['吸烟史']}，累计包年：{b['吸烟包年']}；饮酒：{b['饮酒史']}。烫食习惯：{b['烫食习惯']}，反流症状：{b['反流症状']}。"
    vitals=f"体温 {r.uniform(36.1,36.9):.1f} ℃，脉搏 {r.randint(63,88)} 次/分，呼吸 {r.randint(15,20)} 次/分，血压 {r.randint(112,139)}/{r.randint(68,86)} mmHg。"
    if kind in ('门诊','诊断','问卷','入院'):
        initial=kind in ('问卷','门诊')
        add('主诉' if kind!='问卷' else '筛查缘由',('外院提示食管病变，携病情摘要就诊。' if route=='transfer' else '参加本次上消化道风险评估；既往病历由本人陈述。') if initial else ctx['complaint']+'。')
        if not initial:
            ref=last('内镜')
            hx=f"{ref['when'][:10]} 行胃镜检查，提示食管中段病变。" if ref else '外院检查资料未齐。'
            if biopsy:
                hx+=f"病理（{biopsy['when'][:10]} 取材）："+'；'.join(a['specimen']+' '+a['fields']['病理诊断'] for a in samples)+'。'
                if last('补充报告'):hx+=last('补充报告')['fields']['补充意见']+'。'
            if last('治疗记录'):hx+='既往接受'+last('治疗记录')['fields']['治疗方式']+'，本次就诊评估治疗后情况。'
            if op:hx='既往接受'+op['fields']['手术名称']+'。近日复查提示吻合口病变，病理提示复发。'
            add('现病史',hx+'近来饮食以软食为主，未诉呕血或黑便。睡眠一般，二便如常。')
        else:add('症状询问',('近 '+str(ctx['days'])+' 周'+ctx['complaint']+'，无明显呕血、黑便。' if bulky else '近一个月未诉进行性吞咽困难、呕血或黑便。')+'近期体重变化未作连续记录。')
        add('既往史及家族史',oldhx);add('个人史及生活习惯',habits)
        bmi=int(b['体重kg'])/(int(b['身高cm'])/100)**2
        add('体格检查',vitals+f"身高 {b['身高cm']} cm，体重 {b['体重kg']} kg，BMI {bmi:.1f} kg/m²。浅表淋巴结未触及明显肿大，腹软，无明显压痛。")
        if kind=='问卷':
            add('风险评估',f"筛查风险：{f['筛查风险']}。问卷由受检者自述，缺失项目未纳入本次评估。")
        elif kind=='门诊':add('初步意见','外院转诊，原始病理切片未随诊携带。食管病变性质待查。')
        elif kind=='诊断':
            add('辅助检查',dict(priorct['sections'])['影像诊断'].replace('\n',' ') if priorct else '暂无可供比较的影像。')
            add('诊断意见',f"食管中段{f['诊断意见']}（内镜活检）。"+('目前未证实浸润癌，不作浸润癌临床分期。' if f['临床分期']=='不适用' else f"临床分期：{f['临床分期']}。"+('纵隔淋巴结影像学可疑，尚无淋巴结组织学证据。' if bulky else '目前考虑局限性病变，实际浸润层次待切除标本评估。')))
        else:
            add('入院诊断',f['入院原因']+'。')
            add('专科情况','入院时神志清楚，能自行进食，查体未见明显脱水征象。入院评估及术前相关检查另见本次住院记录。')
    elif kind=='内镜':
        text=f['内镜所见'];repeat=last('内镜')
        normal='未见明确' in text
        relapse='吻合口' in text
        targets=[a for a in p['events'] if a['parent']==e['id'] and a['kind']=='病理']
        add('检查指征',('复查。前次内镜日期 '+repeat['when'][:10]+'。' if repeat else '上消化道病变筛查 / 性质评估。')+('检查范围：吻合口及胸内胃。' if relapse else '检查范围：食管、胃及十二指肠降段。'))
        add('检查方式',r.choice(['电子胃镜，白光观察，局部窄带成像。','高清电子胃镜，白光及图像增强观察。']))
        if normal:desc='食管腔通畅，黏膜色泽均匀，血管纹理可辨，未见明确隆起或溃疡。'+('原治疗处瘢痕平整。' if op or route=='rfa' else '')
        elif relapse:desc='食管胃吻合口旁见局灶结节样隆起，黏膜充血，触之质脆，镜身可通过。'
        elif route=='benign':desc='食管中段局部黏膜充血、水肿，散在浅表糜烂，未见明显占位。'
        else:
            desc=f'食管中段{wall}，{site}，见'+('不规则隆起伴表面浅溃疡，局部管腔稍狭窄，镜身通过有轻度阻力。' if bulky else f'一片浅表发红区，约 {length} × {width} mm，边界尚清，表面微颗粒样。')
            desc+='图像增强观察局部血管形态不规则，病变区与周围黏膜分界尚可。'
        add('食管',desc)
        add('胃及十二指肠',r.choice(['胃底黏液湖少量、清亮。胃体皱襞走向自然，胃窦散在点状充血，幽门圆，开闭尚可。','胃内少量泡沫，冲洗后观察。胃体黏膜光滑，胃角弧形，胃窦红白相间，未见明显溃疡。'])+'十二指肠球部及降段未见明显异常。' if not relapse else '术后胃腔形态改变，残胃黏膜散在充血；本次重点观察吻合口。')
        add('取材记录','；'.join(a['specimen']+'（'+('吻合口' if relapse else '食管中段病灶旁' if j else '食管中段病灶')+'，'+str(2+int(a['specimen'][-1])%3)+' 块）' for j,a in enumerate(targets))+'。' if targets else '本次未取材。')
        add('内镜诊断',diagnoses.endoscopy(ctx,route,normal,relapse,bulky,op,repeat,targets))
    elif kind=='病理':
        sample=f['标本类型'];diag=f['病理诊断']
        is_biopsy=sample=='活检标本'
        scar='复发' in diag
        where='吻合口' if scar else '食管中段病灶旁' if '另一取材点' in diag else '食管中段'
        f['取材部位']=where
        number=2+int(e['specimen'][-1])%3
        add('送检信息',f"标本号：{e['specimen']}　 标本类型：{sample}　 取材部位：{where}")
        add('临床摘要',('吻合口局灶性病变，术后复查。' if scar else '胃镜提示食管中段局部异常，送检明确病变性质。') if is_biopsy else '食管病变切除术后，送检评估浸润及切缘。')
        if is_biopsy:gross=f'灰白至灰褐色细小组织 {number} 块，直径 0.1～0.3 cm，质软，全部取材，包埋 1 盒。'
        elif sample=='内镜切除标本':gross=f'展平固定黏膜组织 1 片，大小 {length+10} × {width+9} mm，中央略凹陷区约 {length} × {width} mm。周缘及基底涂墨，连续切片送检。'
        else:gross=('吻合口旁切除组织一件，局部见结节。' if scar else f'食管切除标本一件，黏膜面见不规则病灶，长径约 {length/10:.1f} cm。')+'分别取病灶、两端切缘及周围组织送检。'
        add('肉眼所见',gross)
        if '不足' in diag:micro='组织细小，部分挤压变形，仅见少量鳞状上皮，难以评价病变全貌。'
        elif '炎性' in diag or '未见' in diag:micro='鳞状上皮轻度增生，黏膜内少量慢性炎细胞浸润。送检范围内未见明确恶性证据。'
        elif '瘤变' in diag:micro=('鳞状上皮层次紊乱，异型细胞累及上皮大部，核深染，极性消失。' if '高级别' in diag else '鳞状上皮基底层增厚，轻度异型增生局限于上皮下部。')+'所见范围内未见明确间质浸润。'
        else:micro='异型鳞状细胞呈巢状或条索状排列，核大深染，局灶见细胞间桥，伴间质炎细胞浸润。'
        if 'ypT' in diag:micro+='局部纤维化及组织细胞反应，可见残余癌巢。'
        if 'N1' in diag:micro+='病灶旁见淋巴管内癌栓，食管旁一枚淋巴结内见转移性癌巢。'
        add('镜下所见',micro)
        if is_biopsy and '鳞状细胞癌' in diag:add('免疫组化','异型细胞 p40（+），CK5/6（+）。结合形态，支持鳞状分化。')
        add('病理诊断',diagnoses.pathology(p,e))
        if is_biopsy:add('备注','结论仅限本次送检组织。' if '不足' not in diag else '本次材料不足以排除更高级别病变，需结合内镜重新取材评估。')
    elif kind=='补充报告':
        add('原报告信息',f"关联文书：{e['parent']}　 标本号：{f['标本号']}")
        add('补充检查','原蜡块连续深切片复阅。鳞状上皮异型性明显，Ki-67 阳性细胞分布扩展至上皮中上层。')
        add('补充意见','结合深切片及免疫组化，支持食管鳞状上皮高级别上皮内瘤变，维持原诊断。新增切片未见明确间质浸润。本次未另行取材。')
    elif kind=='CT':
        add('临床资料','食管病变'+('治疗后复查。' if e['stage']=='随访' else '，评估局部范围及胸部情况。'))
        add('检查技术','胸部 CT 平扫及增强扫描，范围自肺尖至膈面。重建纵隔窗及肺窗，结合冠状位图像观察。')
        if priorct:add('对比检查',priorct['when'][:10]+' 胸部 CT。')
        desc,impression=diagnoses.imaging(p,e,op,priorct)
        add('食管及纵隔',desc+('纵隔内见数枚淋巴结影，较大者短径约 10 mm。' if bulky and not op else '纵隔及双肺门未见明显肿大淋巴结。'))
        add('肺及胸膜','双肺纹理清晰，气管、主支气管通畅。双肺未见明确占位性病灶。双侧胸腔未见明显积液。')
        add('心脏及其他','心影未见明显增大，心包腔未见积液。扫描范围内肋骨及胸椎未见明确骨质破坏。')
        add('影像诊断',impression)
    elif kind=='手术':
        proc=f['手术名称'];local='黏膜' in proc
        add('术前诊断',biopsy['fields']['病理诊断'] if biopsy else '食管病变')
        add('手术名称',proc)
        add('麻醉及时间',f"全身麻醉　 开始 {e['when'][11:]}　 结束 {dt(e['when'],r.randint(47,85) if local else 103)[11:]}")
        add('术中所见',('吻合口旁局限性结节。' if '复发' in proc else f'食管中段{wall}见病变，{site}，纵径约 {length} mm。')+'术中核对病灶位置，与术前内镜定位相符。')
        add('手术经过',('内镜下整块切除病变，标本展平固定。复核创面，未见活动性出血。' if local else '按计划完成'+proc+'，复核切除范围及术野情况。术中生命体征平稳。')+'标本核对后送病理检查。')
        add('标本去向','，'.join(s['id'] for s in p['specimens'] if s['source']==e['id'])+'，病理科。')
        add('术后去向','麻醉复苏后返回病房，交接手术记录及观察事项。')
    elif kind=='出院':
        add('住院信息',f"入院日期：{f['入院日期']}  出院日期：{f['出院日期']}  住院天数：{f['住院天数']}天")
        add('入院情况',('食管病变术后，发现吻合口结节。' if '复发' in f['诊疗经过'] else '门诊内镜及病理提示食管中段病变，为进一步治疗收入院。')+'入院时一般情况尚可，无明显活动性出血。')
        add('诊疗经过',f"入院后完善血常规、肝肾功能及凝血检查。于 {op['when'][:10]} 行{op['fields']['手术名称']}。术后监测生命体征，逐步恢复饮食。")
        add('病理结果',f"标本号：{biopsy['specimen']}  {biopsy['fields']['病理诊断']}。" if biopsy and biopsy['visit']==e['visit'] else '出院时最终病理尚未回报。')
        current=biopsy if biopsy and biopsy['visit']==e['visit'] else None
        summary=('食管胃吻合口' if '复发' in f['诊疗经过'] else '食管中段')+(current['fields']['病理诊断'] if current else '病变')
        items=[summary+'，'+f['诊疗经过']+'后。']
        if b['既往史'] in ('高血压','糖尿病'):items.append(b['既往史']+'（既往确诊）。')
        add('出院诊断',diagnoses.numbered(*items))
        add('出院情况','一般状态平稳，体温正常，腹软，未诉呕血、黑便。出院去向：回家。')
        add('随访安排','门诊复诊，携带本次住院资料及病理报告，复查计划见专科随访单。')
    elif kind=='治疗记录':
        add('本次治疗',f['治疗方式']+'，第 '+f.get('周期',f.get('记录序号'))+' 次记录。')
        add('治疗前评估',vitals+'目前能自行进食，无发热及明显活动性出血。')
        add('近期检查',('最近一次病理提示'+biopsy['fields']['病理诊断']+'。' if biopsy else '外院资料待补。')+'相关实验室报告详见检验记录。')
        add('治疗经过',f"本次完成{f['治疗方式']}相关处置，过程记录见专科治疗单。观察期间未诉明显胸闷、气促。")
        add('离院情况','意识清楚，能自行活动。不良反应与疗效分开记录，后续复评。')
    elif kind=='随访':
        prior=last('随访')
        add('随访方式',('门诊复诊，前次随访日期 '+prior['when'][:10]+'。' if prior else '首次专科门诊随访。'))
        add('既往诊疗',('既往接受'+op['fields']['手术名称']+'。' if op else '既往接受'+last('治疗记录')['fields']['治疗方式']+'。' if last('治疗记录') else '既往行上消化道筛查及相关检查。'))
        add('近期情况',('吻合口活检病理提示复发，本次就诊核对病理结果。' if f['复发状态']=='已确认' else r.choice(['近来进食情况尚可，未述进行性吞咽困难。','可进软食，未诉呕血或黑便，日常生活可自理。','近期体重自述无明显变化，偶有餐后不适。'])))
        if priorct and priorct['stage']=='随访':add('影像复查',priorct['when'][:10]+'　'+dict(priorct['sections'])['影像诊断'].replace('\n',' '))
        add('随访结论','。'.join(k+'：'+v for k,v in f.items())+'。')
        add('后续安排','转专科进一步评估。' if f['复发状态']=='已确认' else '继续门诊随访，后续结果以实际复诊记录为准。')
    elif kind=='结局记录':
        add('信息来源','随访登记及联络记录。')
        add('末次已知状态','末次确认存活日期：'+f['末次确认存活']+'。')
        add('随访终止原因',f['随访终止原因'])
        add('补充记录',{'死亡':'家属反馈死亡，死亡日期：'+e['when'][:10]+'，具体死因未核实。','失访':'后续联络未成功。失访登记日不作为死亡日期。','转院':'患者转外院继续诊疗，未取得转院后的原始资料。'}[f['随访终止原因']])
    else:raise ValueError(kind)
    e['sections']=sections
    for k,v in sections:
        if k in ('诊断意见','影像诊断','病理诊断','内镜诊断','出院诊断','补充意见'):e['impression']=v
