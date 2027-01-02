"""Synthetic hospital exports for governance. No evaluation data in input/."""
from collections import Counter
from datetime import datetime, timedelta
import json
import random

from PIL import Image, ImageDraw, ImageFont
from pydicom import dcmread
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen.canvas import Canvas

from . import media
from .export import digest

SITES = ('H01','H02','H03')
SCENARIOS = ('分瓶取材','混合取材','延迟回报','图片待定位','病理冲突','来源异常')
SCC = '鳞癌'


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(json.dumps(data, ensure_ascii=False, indent=2).encode())


def document(path, lines):
    if path.suffix == '.pdf':
        pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
        page = Canvas(str(path), invariant=1)
        page.setFont('STSong-Light', 18)
        page.drawString(42, 778, lines[0])
        page.line(42, 758, 550, 758)
        page.setFont('STSong-Light', 12)
        for j, line in enumerate(lines[1:]):
            page.drawString(42, 728-j*26, line)
        page.save()
    elif path.suffix == '.png':
        im = Image.new('RGB',(1500, 100+len(lines)*66),'white')
        draw = ImageDraw.Draw(im)
        font = ImageFont.truetype('simsun.ttc',32)
        for i, line in enumerate(lines):
            draw.text((42, 36+i*66), line, fill='black', font=font)
        im.save(path)
    else:
        path.write_bytes('\n'.join(lines).encode())


def build(root, count, seed, progress):
    if not 1 <= count <= 300 or not 1 <= seed <= 999999:
        raise ValueError('治理仿真支持 1–300 人，种子范围 1–999999')
    root.mkdir(parents=True,exist_ok=False)
    rng = random.Random(seed)
    stats = dict(profile='governance',version='governance-1.1',seed=seed,people=count,
                 routes=Counter(),sites=Counter(),types=Counter(),events=0,images=0,
                 series=0,stays=0,labs=0,specimens=0,indexes=3,checksums={})
    answers = {}
    for site,org in enumerate(SITES):
        folder = root/'input'/org
        folder.mkdir(parents=True)
        mappings = []
        batches = [[] for _ in range(5)]
        for i in range(site,count,3):
            scenario = (i//3 + site) % len(SCENARIOS)
            stats['routes'][SCENARIOS[scenario]] += 1
            stats['sites'][org] += 1
            code = f'G{seed:06}{i+1:04}'
            name = '仿真' + '甲乙丙丁戊己庚辛'[i//3 % 8]
            sex = rng.choice(('男','女'))
            born = f'{rng.randint(1948,1982)}-06-15'
            patient = dict(master=code,name=name,sex=sex,born=born)
            sources = {}
            for system in ('HIS','LIS','ENDO','PATH','PACS','EMR'):
                src = dict(system=system,issuer=org,type='患者号',number=f'{system}{i//3+1:06}')
                mappings.append(dict(patient,**src,start='',end=''))
                sources[system] = src
            start = datetime(2025,1,1,9) + timedelta(days=rng.randrange(100))
            encounter = code+'V1'
            serial = 0

            def add(system, kind, day, lines=(), *, batch=0, file=None, ext='.txt',
                    stage='诊断', delay=0, title=None, **attrs):
                nonlocal serial
                serial += 1
                obj = f'{code}-{serial:03}'
                at = start + timedelta(days=day)
                signed = at + timedelta(days=delay,hours=2)
                if file is None:
                    file = folder/(obj+ext)
                    document(file,[f'{org} 模拟医院   {title or kind}   【仿真】',
                        f'姓名：{name}    性别：{sex}    院内编号：{code}',
                        f'出生日期：{born}',
                        f'就诊编号：{encounter}    来源单号：{obj}',
                        f'发生时间：{at:%Y-%m-%d %H:%M}    报告日期：{signed:%Y-%m-%d}',*lines])
                row = dict(sources[system],object=obj,version=1,kind=kind,title=title or kind,
                           encounter=encounter,stage=stage,file=file.name,
                           when=str(at)[:16],signed=str(signed)[:16],
                           available=str(signed+timedelta(minutes=30))[:16])
                row.update(attrs)
                batches[batch].append(row)
                stats['types'][kind] += 1
                if kind in ('内镜关键帧','CT 切片'):
                    stats['images'] += 1
                else:
                    stats['events'] += 1
                return row

            add('EMR','病历',0,['主诉：间断吞咽不适，拟进一步检查。','家族史：父亲曾患食管鳞癌。',
                '既往史：未见明确恶性肿瘤记录。','联系人：仿真家属  电话：13000000000'],
                stage='早筛',title='门诊病历',ext='.png' if scenario==5 else '.txt')
            value = rng.randint(131,155)
            unit = 'mg/?' if scenario==5 else 'g/dL' if site==1 else 'g/L'
            reading = f'{value/10:.1f} — g/dL 11-16' if unit=='g/dL' else f'{value} — {unit} 110-160'
            add('LIS','检验',0,['序号 简称 项目 结果 提示 单位 参考区间','1 HGB 血红蛋白 '+reading],
                title='血红蛋白测定')
            stats['labs'] += 1

            acc = 'E'+code
            a,b = rng.randint(24,28),rng.randint(32,36)
            sites = {'A':f'距门齿 {a} cm','B':f'距门齿 {b} cm'}
            mixed = scenario == 1
            tubes = [['A','B']] if mixed else [['A'],['B']]
            order = code+'P'
            samples = [(code+f'S{j+1:02}', targets) for j,targets in enumerate(tubes)]
            collection = []
            for tube,targets in samples:
                pieces = sum(2 if k=='A' else 3 for k in targets)
                collection.append(f'取材号 {order}{len(collection)+1}  {tube}  '+ '、'.join(targets) + f'  活检 {pieces} 块')
            add('ENDO','内镜',1,[f'检查号：{acc}',f'病灶 A：{sites["A"]}，浅表凹陷，约 12 × 8 mm。',
                f'病灶 B：{sites["B"]}，不规则隆起，约 20 × 15 mm。',
                '图像定位：A 对应 F01–F03，B 对应 F04–F05。' if scenario==3 else
                '图像定位：A 对应 F01–F03，B 对应 F04–F06。',
                '取材：A 取 2 块，B 取 3 块。'+('混装一瓶。' if mixed else '分瓶送检。'),
                '内镜诊断：食管两处病变，性质待病理。'],ext='.pdf',title='电子胃镜报告',
                accession=acc,lesions=sites)
            for j in range(1,7):
                frame = f'F{j:02}'
                mode = 'NBI' if j in (2,5) else 'WLI'
                path = folder/f'{acc}-{frame}-{mode}.png'
                media.scope(path,patient,dict(id=path.stem))
                target = 'A' if j<=3 else 'B'
                if j==6 and scenario==3:
                    target = ''
                add('ENDO','内镜关键帧',1,file=path,accession=acc,frame=frame,mode=mode,
                    title=f'{frame} · {mode}',target=target)
            add('ENDO','取材记录',1,[f'检查号：{acc}',f'申请号：{order}',*collection],
                title='内镜活检取材记录',parent=acc,request=order)
            add('PATH','病理申请单',1,[f'申请号：{order}',f'取材检查号：{acc}',
                f'A {sites["A"]}，B {sites["B"]}',*collection,'申请项目：组织病理学检查'],
                ext='.pdf',parent=acc,request=order)
            stats['specimens'] += len(samples)
            for j,(tube,targets) in enumerate(samples):
                place = '、'.join(sites[k] for k in targets)
                def pathology(label, batch=0, supplement=False):
                    slide = tube + ('-02' if supplement else '-01')
                    return add('PATH','补充报告' if supplement else '病理',1,
                        [f'申请号：{order}',f'取材检查号：{acc}',f'标本号：{tube}',f'取材号：{order}{j+1}',
                        '标本类型：活检标本',f'取材部位：{place}',f'切片号：{slide}',
                        '镜下所见：见异型鳞状上皮细胞呈浸润性巢团。' if label==SCC else
                        '镜下所见：鳞状上皮异型增生，未见明确浸润。',
                        ('补充意见：' if supplement else '病理诊断：')+label,
                        f'{tube} {label}'],parent=acc,sample=tube,targets=targets,
                        request=order,collection=order+str(j+1),slide=slide,label=label,
                        batch=batch,delay=9 if batch else 3,
                        title=('病理补充报告 ' if supplement else '病理更正报告 ' if batch==2 else '活检病理报告 ')+tube[-3:])
                if j==0:
                    pathology(SCC if mixed else '高级别上皮内瘤变')
                else:
                    result = pathology(SCC,batch=int(scenario==2))
                    if scenario==4:
                        pathology('高级别上皮内瘤变',supplement=True)
                    if scenario==0:
                        revised = pathology('高级别上皮内瘤变',batch=2)
                        # The source object persists, while the amended document has its own number.
                        revised.update(object=result['object'],version=2)
                        batches[3].append(dict(revised,version=3,withdraw=True,
                            available=str(start+timedelta(days=12))[:16]))

            ct = 'C'+code
            add('PACS','CT',2,[f'检查号：{ct}','影像诊断：胸段食管壁局部增厚，建议结合内镜。'],
                accession=ct,title='胸部 CT 平扫')
            stats['series'] += 1
            for n,(file,_) in enumerate(media.series(folder,dict(code=sources['PACS']['number'],
                    sex=sex,born=born),dict(id=ct,when=str(start+timedelta(days=2))[:16]),5)):
                ds = dcmread(file)
                ds.AccessionNumber = ct
                if scenario==5 and n==2:
                    ds.PatientID = 'SIM-MISMATCH'
                ds.save_as(file)
                add('PACS','CT 切片',2,file=file,accession=ct,title=f'胸部 CT 第 {n+1} 层')
            if scenario==5:
                bad = folder/(ct+'-broken.dcm')
                bad.write_bytes(b'ECFL SYNTHETIC INVALID DICOM')
                add('PACS','CT 切片',2,file=bad,accession=ct)
                add('HIS','病历',0,['院内旧号资料，待核对。'],number='EXPIRED'+code)
                mappings.append(dict(patient,**dict(sources['HIS'],number='EXPIRED'+code),
                                     start='2020-01-01',end='2024-01-01'))
                stats['stays'] += 1
                add('HIS','出院',4,['入院日期：2025-01-02','出院日期：2025-01-01','住院天数：3天'])

                lab = next(r for r in reversed(batches[0]) if r['kind']=='检验')
                add('LIS','检验',0,file=folder/lab['file'])
                stats['labs'] += 1
            encounter = code+'V2'
            if scenario==0:
                add('HIS','手术',15,['手术名称：内镜黏膜下剥离术',f'手术部位：{sites["A"]}',
                    f'术前内镜：{acc} 病灶 A。'],stage='治疗',parent=acc,target='A')
            encounter = code+'V3'
            add('HIS','随访',90,['复发状态：未评估；生存状态：存活；转移状态：未知。',
                '随访方式：电话。'],stage='随访')
            answers[code] = dict(org=org,scenario=scenario,hgb=value,exam=acc,
                scc={0:[3,3,0,0,0],2:[0,3,3,3,3],3:[2]*5,5:[3]*5}.get(scenario,[0]*5))
            progress(len(answers),count)

        save(folder/'index.json',mappings)
        batches[4] = sum(batches[:4],[])
        for n,rows in enumerate(batches,1):
            for row in rows:
                row['digest'] = digest(folder/row['file'])
            save(folder/f'{n}.json',rows)
        for path in sorted(folder.iterdir()):
            stats['checksums'][path.relative_to(root).as_posix()] = digest(path)
    save(root/'truth'/'answers.json',answers)
    save(root/'summary.json',stats)


def verify(root):
    summary = json.loads((root/'summary.json').read_text('utf8'))
    actual = {p.relative_to(root).as_posix():digest(p) for p in (root/'input').rglob('*') if p.is_file()}
    if actual != summary['checksums']:
        raise ValueError('治理输入文件或摘要不一致')
    for site in SITES:
        def read(n):
            return json.loads((root/'input'/site/f'{n}.json').read_text('utf8'))
        rows = sum((read(n) for n in range(1,5)),[])
        if rows != read(5):
            raise ValueError('重放清单不一致')
        versions = Counter()
        for r in rows:
            versions[r['object']] += 1
            if (versions[r['object']] != r['version'] or
                actual.get(f"input/{site}/{r['file']}") != r['digest'] or
                not r['when'] <= r['signed'] <= r['available']):
                raise ValueError(r['object'])
    return dict(people=summary['people'],files=len(actual),checked='governance')
