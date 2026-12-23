"""Case-linked synthetic impressions. Each conclusion is limited to its specimen or study."""
from .facts import rng

def numbered(*parts):
    return '\n'.join(f'{i}. {t}' for i,t in enumerate(parts,1)) if len(parts)>1 else parts[0]

def endoscopy(ctx,route,normal,relapse,bulky,op,repeat,targets):
    if relapse:return '食管胃吻合口旁结节，表面易出血。需鉴别术后炎性增生与局部复发，已取活检。'
    if normal:
        if op or route=='rfa':return '食管中段治疗后瘢痕，局部平整，未见明确残留或新生病变。'
        return '本次食管检查未见明确新发病变。' if repeat else '食管黏膜未见明确异常。'
    if route=='benign':return '食管中段局灶性糜烂，倾向炎性改变，已取活检。'
    loc=f"食管中段{ctx['wall']}（{ctx['site']}）"
    if bulky:return numbered(loc+'溃疡隆起性病变，考虑恶性，已取活检。','病变段管腔轻度狭窄，内镜尚可通过。')
    reason='表浅型病变，考虑鳞状上皮肿瘤性病变，浸润深度待评估。'
    if route=='low':reason='局灶黏膜粗糙伴发红，性质待定。'
    sampling='病灶及其旁黏膜分瓶送检。' if len(targets)>1 else '病灶区已取活检。'
    return loc+reason+sampling

def pathology(p,e):
    f=e['fields'];ctx=p['context'];diag=f['病理诊断'];kind=f['标本类型']
    r=rng(e['id'],'histology')
    grade=rng(p['code'],'grade').choice(['高分化','中分化']) if p['truth']['label']!='浸润癌' else '中分化'
    prefix='（'+f['取材部位']+'，'+kind+'）'
    if kind=='活检标本':
        if '不足' in diag:result='鳞状上皮碎片伴挤压变形，组织量少，无法可靠判断异型程度。'
        elif '未见' in diag:result='病灶旁鳞状黏膜轻度慢性炎，所取组织内未见明确上皮内瘤变或癌。'
        elif '炎性' in diag:result='鳞状黏膜慢性炎伴反应性增生，未见明确异型增生。'
        elif '瘤变' in diag:result='鳞状上皮'+diag+'。本次切片未见明确间质浸润。'
        elif '复发' in diag:result='见浸润性鳞状细胞癌，结合既往手术史及取材部位，符合局部复发。'
        else:result='鳞状细胞癌，所见区域呈'+grade+'形态。标本浅表，不能据此判定最深浸润层次。'
        return prefix+result
    if '复发' in diag:return numbered(prefix+'复发性鳞状细胞癌，累及吻合口旁纤维组织。','送检组织切缘未见癌。未送检区域淋巴结。')
    size=f"{ctx['mm']} × {ctx['width']} mm"
    marks=[]
    stage=next((v for v in diag.split() if v.startswith(('pT','ypT'))),'')
    if '瘤变' in diag:
        marks.append(prefix+f'鳞状上皮{diag}，范围约 {size}。连续切片未见明确浸润癌。')
    else:
        depth=next(v for k,v in [('T1a','黏膜肌层'),('T1b','黏膜下层'),('T2','固有肌层'),('T3','外膜')] if k in stage)
        extension=f'（自黏膜肌层下缘向下约 {r.randrange(350,1100,50)} μm）' if 'T1b' in stage else ''
        tumor='新辅助治疗后残余鳞状细胞癌' if stage.startswith('yp') else '鳞状细胞癌'
        dim='瘤床范围' if stage.startswith('yp') else '病灶大小'
        marks.append(prefix+f'{tumor}，{grade}，{dim}约 {size}，浸润至{depth}{extension}。')
        background=r.choice(['邻近黏膜见局灶高级别鳞状上皮内瘤变。','邻近黏膜慢性炎，伴反应性增生。'])
        marks.append(('局灶见淋巴管内癌栓，未见神经侵犯。' if 'N1' in stage else '未见明确脉管侵犯及神经侵犯。')+background)
    if kind=='内镜切除标本':
        marks.append(f'水平切缘及垂直切缘均阴性，病变距最近水平切缘 {r.randint(2,4)} mm，距垂直切缘 {r.choice([0.4,0.6,0.8])} mm。')
    else:
        marks.append(f'近端、远端及环周切缘均未见癌，最近环周切缘距离 {r.randint(2,7)} mm。')
        n=r.randint(16,29);pos=int('N1' in stage);a=r.randint(4,7)
        marks.append(f'区域淋巴结转移 {pos}/{n} 枚（食管旁 {pos}/{a}，其余纵隔 0/{n-a-5}，胃左动脉旁 0/5）。')
    if stage:marks.append(f'病理分期：{stage}。')
    return numbered(*marks)

def imaging(p,e,op,prior):
    bulky=p['truth']['label']=='浸润癌';route=p['truth']['route']
    if op and '根治' in op['fields']['手术名称']:
        post='食管切除、胃代食管术后，胸内见管状胃影。'
        if '可疑' in e['fields']['检查结论']:
            return post+'吻合口旁新见约 12 × 9 mm 结节样软组织影，增强后轻度强化。',numbered('吻合口旁较前新发软组织结节，局部复发不能除外，需结合内镜及组织学检查。','本次胸部扫描未见明确肺转移征象。')
        return post+'吻合口周围脂肪间隙尚清，未见明确结节。','食管癌术后改变。吻合口区未见明确复发征象，胸内未见新发可疑转移灶。'
    if not bulky:return '食管中段管壁未见明显增厚，周围脂肪间隙尚清。','内镜提示的食管中段表浅病变在本次 CT 上显示不清。胸内未见明显肿大淋巴结及明确肺转移征象。'
    initial=rng(p['code'],'ct').randint(11,16)
    thickness=round(initial*.63) if route=='drug' and e['stage']=='随访' else initial
    e['wall_mm']=thickness
    desc=f"食管中段管壁不规则增厚，累及长度约 {p['context']['mm']} mm，最厚约 {thickness} mm，增强后不均匀强化。"
    if prior:
        prev=prior['wall_mm']
        compare=f'食管中段管壁增厚较前减轻（由 {prev} mm 减至 {thickness} mm）。' if thickness<prev else '食管中段管壁增厚程度与前次相仿。'
        return desc,numbered(compare,'纵隔淋巴结较前无明显变化。双肺未见明确新发转移灶。')
    return desc,numbered('食管中段不规则壁增厚，符合食管肿瘤影像表现。','纵隔淋巴结稍大，转移可能。扫描范围内未见明确肺转移征象。')
