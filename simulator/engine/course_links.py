"""Rebuild only the companion records for the fixed clinical course archive."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tarfile

from openpyxl import load_workbook
from pypdf import PdfReader

from .facts import person, scenario, ROUTES
from .narrative import enrich

DATA = Path(__file__).resolve().parents[2]/'data'
DEST = DATA/'course-16-governance.json'
ARCHIVE = '82cfa3fc1183038de10b0699bad410af58e12ba27c145a5ea18f1b8aa1629326'
SEED = 261234


def originals_raw():
    raw = b''.join((DATA/f'course-16.tar.xz.{n:03}').read_bytes() for n in range(1,4))
    if sha256(raw).hexdigest() != ARCHIVE:
        raise ValueError('原始仿真分卷校验失败')
    files = {}
    with tarfile.open(fileobj=BytesIO(raw),mode='r|xz') as archive:
        for item in archive:
            if item.isfile():
                files[item.name.removeprefix('./')] = archive.extractfile(item).read()
    return files


def originals():
    files = originals_raw()
    index = {}
    for name,data in files.items():
        if not name.endswith('00_批次汇总.xlsx'):
            continue
        book = load_workbook(BytesIO(data),read_only=True,data_only=True)
        rows = iter(book['报告清单'].values)
        columns = next(rows)
        for row in rows:
            d = dict(zip(columns,row))
            key = d['事件编号'],d['报告类型']
            if key[1] not in ('内镜','内镜关键帧','病理'):
                continue
            content = files[name.rsplit('/',1)[0]+'/'+d['相对路径']]
            if key in index:
                raise ValueError(key)
            index[key] = d,content
        book.close()
    return index


def generate():
    index = originals()
    records = []
    for i in range(16):
        p = person(SEED,i,scenario(SEED,i,list(ROUTES)))
        enrich(p)
        def source(event,kind):
            d,data = index.pop((event['id'],kind))
            if (d['医院编码'],d['患者ID'],d['就诊编号'],str(d['流水号']),d['发生时间']) != (
                    p['org'],p['code'],event['visit'],event['accession'],event['when']):
                raise ValueError(('原始事件不匹配',event['id'],d['流水号'],event['accession']))
            if kind=='病理':
                text = ''.join(page.extract_text() for page in PdfReader(BytesIO(data)).pages)
                if event['specimen'] not in text or ''.join(event['impression'].split()) not in ''.join(text.split()):
                    raise ValueError('原病理与取材记录不符 '+event['id'])
            return dict(event=event['id'],accession=event['accession'],file=d['文件名'],
                        digest=sha256(data).hexdigest())

        for exam in p['events']:
            if exam['kind']!='内镜':
                continue
            report = source(exam,'内镜')
            frame = source(exam,'内镜关键帧')
            notes = dict(exam['sections'])['取材记录']
            samples = []
            lesions = {}
            for path in p['events']:
                if path['kind']!='病理' or path['parent']!=exam['id']:
                    continue
                sample = path['specimen']
                if sample not in notes or path['visit']!=exam['visit']:
                    raise ValueError(sample)
                site = path['fields']['取材部位']
                adjacent = '病灶旁' in site
                if not adjacent:
                    if lesions:
                        raise ValueError('定位不唯一 '+exam['id'])
                    lesions['A'] = site if site=='吻合口' else site+' '+p['context']['site']
                diagnosis = path['fields']['病理诊断']
                label = {'鳞状细胞癌':'鳞癌','吻合口复发':'鳞癌','高级别上皮内瘤变':'高级别上皮内瘤变',
                         '低级别上皮内瘤变':'低级别上皮内瘤变','慢性炎性改变':'慢性炎性改变'}.get(diagnosis,'')
                samples.append(dict(report=source(path,'病理'),sample=sample,site=site,
                    collection=sample+'-C',targets=[] if adjacent else ['A'],
                    label=label,quote=path['impression'],collected=path['when'],signed=path['signed']))
            records.append(dict(org=p['org'],code=p['code'],encounter=exam['visit'],report=report,
                lesions=lesions,frame=dict(frame,frame='F01',target='A' if lesions else ''),
                collectionNote=notes,samples=samples))
    if len(records)!=37 or any(k!='病理' for _,k in index):
        raise ValueError('原始内镜覆盖不完整')
    return dict(schema='course-16-links-v1',seed=SEED,archive=ARCHIVE,records=records)


def refresh():
    result = generate()
    content = json.dumps(result,ensure_ascii=False,indent=2).encode()+b'\n'
    if not DEST.exists() or DEST.read_bytes()!=content:
        tmp = DEST.with_suffix('.json.part')
        tmp.write_bytes(content)
        tmp.replace(DEST)
    rows = result['records']
    return dict(people=len({r['code'] for r in rows}),exams=len(rows),sampled=sum(bool(r['samples']) for r in rows),
                specimens=sum(len(r['samples']) for r in rows),output=str(DEST))
