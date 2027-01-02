"""Five hospital-delivery rounds. Only input/ may be shared with the importer."""
from collections import Counter, defaultdict
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from openpyxl import load_workbook
from pydicom import dcmread

from . import VERSION, clinical_render, course_links, media
from .checks import check
from .export import digest, excel
from .facts import person, scenario, ROUTES, rng
from .narrative import enrich

SITES = ('H01', 'H02', 'H03')
INDEX = '00_批次汇总.xlsx'
KEYS = ('org', 'name', 'sex', 'born', 'code')
ROUNDS = ['首次交付', '后续就诊', '补传', '更正与冲突', '重复与异常']


def token(*args):
    return sha256('|'.join(map(str, args)).encode()).hexdigest()[:16].upper()


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), 'utf8', newline='\n')


def baseline():
    """Read the fixed three-volume archive, never a running platform database."""
    files = course_links.originals_raw()
    grouped = defaultdict(list)
    for path in sorted(k for k in files if k.endswith(INDEX)):
        book = load_workbook(BytesIO(files.pop(path)), read_only=True, data_only=True)
        rows = iter(book['报告清单'].values)
        keys = next(rows)
        for values in rows:
            row = dict(zip(keys, values))
            key = path.rsplit('/', 1)[0] + '/' + row['相对路径'].replace('\\', '/')
            grouped[row['患者ID']].append((row, files.pop(key)))
        book.close()
    if files or len(grouped) != 16 or sum(map(len, grouped.values())) != 665:
        raise ValueError('原始病程清单不一致')
    return grouped


def normalize_ct(data, p):
    ds = dcmread(BytesIO(data))
    if ds.PatientID != p['code'] or ds.PatientBirthDate != p['born'].replace('-', ''):
        raise ValueError('CT 与病程不一致')
    ds.SpecificCharacterSet = 'ISO_IR 192'
    ds.PatientName = p['name']
    out = BytesIO()
    ds.save_as(out, enforce_file_format=True)
    return out.getvalue()


def workbook(path, rows):
    # Freeze Excel metadata so reruns have identical digests.
    excel(path, {'报告清单': rows})
    with ZipFile(path) as z:
        parts = [(name, z.read(name)) for name in z.namelist()]
    from zipfile import ZipInfo, ZIP_DEFLATED
    import re
    with ZipFile(path, 'w') as z:
        for name, data in parts:
            if name == 'docProps/core.xml':
                data = re.sub(b'>[0-9]{4}-[0-9]{2}-[0-9]{2}T[^<]+<', b'>2026-12-31T00:00:00Z<', data)
            z.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)


def cohort(count, seed):
    people = []
    for i in range(count):
        base = i < 16
        source = course_links.SEED if base else seed
        route = scenario(source, i, list(ROUTES))
        p = person(source, i, route)
        # Distinct local patients, including a pair indistinguishable by demographics.
        if i in (19, 20):
            other = people[i-3]
            p['name'] = other['name']
            p['sex'] = other['sex']
            p['born'] = other['born'] if i == 19 else different_day(other['born'])
        enrich(p)
        if check(p):
            raise ValueError(check(p))
        people.append(p)
    return people


def different_day(born):
    d = date.fromisoformat(born)
    return d.replace(day=1 if d.day != 1 else 2).isoformat()


def build(root, count, seed, noise, progress):
    if not 30 <= count <= 48 or not 1 <= seed <= 999999 or not 0 <= noise <= 100:
        raise ValueError('人数 30–120，种子 1–999999，扰动比例 0–100')
    people = cohort(count, seed)
    fixed = baseline()
    incoming, private = root/'input', root/'truth'
    private.mkdir(parents=True)
    inventory, tables = [], defaultdict(list)
    stats = dict(version=VERSION, profile='identity', seed=seed, people=count,
                 baseline=course_links.ARCHIVE, config=dict(noise=noise, rounds=ROUNDS),
                 sites=Counter(), routes=Counter(), errors=Counter(), types=Counter(),
                 formats=Counter(), events=0, labs=0, stays=0, specimens=0, images=0,
                 series=0, indexes=0, rounds=Counter())
    delayed = {27, 28, 29}
    # One controlled first encounter per patient. System patient IDs are never input.
    for i, p in enumerate(people):
        org, code = p['org'], p['code']
        birth = p['born']
        first = p['events'][0]
        day = first['when'][:10]
        stats['sites'][org] += 1
        stats['routes'][p['truth']['route']] += 1
        stats['stays'] += len(p['stays'])
        stats['specimens'] += len(p['specimens'])
        stats['labs'] += sum(len(e.get('labs', [])) for e in p['events'])
        folder = token('folder', seed, code)[:8]
        acc = 'W' + token('exam', seed, code)[:10]

        def emit(wave, kind, ext, data, case, event, when=day, *, ref='', link='', show=False,
                 original='', index_kind=None, status='正常'):
            if isinstance(data, str):
                data = data.encode('utf8')
            base = incoming/f'{wave:02}'/org
            key = token(seed, code, wave, event, len(inventory))
            # Rounds 1–5 use case folders, type folders, date folders and loose files.
            group = {1:folder, 2:kind, 3:when, 4:'', 5:''}[wave]
            name = (('IMG_' if ext == '.png' else '') + key + ext)
            path = base/group/name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as out:
                out.write(data)
            rel = path.relative_to(incoming).as_posix()
            row = dict(path=rel, round=wave, org=org, owner=code, kind=kind, case=case,
                       event=event, digest=sha256(data).hexdigest(), expected=status)
            if ref:
                row['related'] = ref
            if original:
                row['baseline_digest'] = original
            if link:
                row['accession'] = link
            inventory.append(row)
            if wave in (1, 2, 4):
                tables[base].append(dict(医院编码=org, 相对路径=path.relative_to(base).as_posix(),
                    姓名=p['name'] if show else '', 患者ID=code if show else '',
                    性别=p['sex'] if show else '', 出生日期=birth if show else '',
                    报告日期=when, 报告类型=kind if index_kind is None else index_kind, 流水号=link))
            if case not in ('原病程', '新增病程', '基础登记'):
                stats['errors'][case] += 1
            stats['types'][kind] += 1
            stats['formats'][ext] += 1
            stats['rounds'][str(wave)] += 1
            if kind in ('CT 切片', '内镜关键帧'):
                stats['images'] += 1
            else:
                stats['events'] += 1
            return rel

        def note(title, *, name=p['name'], sex=p['sex'], born=birth, pid=code,
                 extra='', recorded=day):
            fields = [('姓名', name), ('性别', sex), ('出生日期', born), ('院内编号', pid)]
            details = '  '.join(k+'：'+v for k, v in fields if v)
            return f"{p['hospital']}  【仿真】\n{title}\n{details}\n报告日期：{recorded}\n{extra}\n"

        twin = i in (16, 19)
        if i in delayed:
            with TemporaryDirectory() as scratch:
                img = Path(scratch)/'image.png'
                media.scope(img, p, {'id':acc})
                waiting = emit(1, '内镜关键帧', '.png', img.read_bytes(), '图片先到', acc,
                               link=acc, status='待关联后回溯')
            emit(3, '内镜', '.txt', note('电子胃镜检查报告', extra='检查号：'+acc),
                 '报告后到', acc, ref=waiting, link=acc)
        else:
            label = {16:'三项相同异号', 19:'三项相同异号', 17:'同名不同生日', 20:'同名不同生日'}.get(i, '基础登记')
            emit(1, '门诊', '.txt', note('门诊病历'), label, 'registration',
                 show=i<16, status='人工复核' if twin else '正常')

        if i < 16:
            for row, data in fixed.pop(code):
                kind = row['报告类型']
                ext = Path(row['文件名']).suffix.lower()
                orig = sha256(data).hexdigest()
                if ext == '.dcm':
                    data = normalize_ct(data, p)
                if kind == 'CT':
                    stats['series'] += 1
                wave = 1 if row['就诊编号'] == first['visit'] else 2
                emit(wave, kind, ext, data, '原病程', row['事件编号'], str(row['报告日期'])[:10],
                     original=orig, show=wave==1)
        else:
            start = 3 if i in delayed else 2
            for j, e in enumerate(p['events']):
                kind, event = e['kind'], e['id']
                ext = clinical_render.extension(p, e, i)
                title = e['title']
                if kind == '病理':
                    title = ('病理诊断报告', '组织病理检查报告单', '病理检查记录')[i % 3]
                elif kind == 'CT':
                    title = ('CT检查报告', '影像诊断报告单', '胸部CT报告')[i % 3]
                if kind == '内镜':
                    title = ('电子胃镜检查报告', '上消化道内镜检查报告', '消化内镜诊疗报告单')[i % 3]
                view = dict(p, birth_label=birth.replace('-', ('-', '/', '')[i % 3]))
                fault = rng(seed, 'noise', event).randrange(100) < noise
                if fault:
                    view['name'] = p['name'][:-1] + ('宁' if p['name'][-1]!='宁' else '安')
                with TemporaryDirectory() as scratch:
                    out = Path(scratch)/('report'+ext)
                    clinical_render.render(out, view, dict(e, title=title))
                    if ext == '.png' and j % 2 == 0:
                        from PIL import Image, ImageDraw
                        with Image.open(out) as scan:
                            stamp = scan.convert('RGB')
                        x, y = stamp.width-225, stamp.height-248
                        draw = ImageDraw.Draw(stamp)
                        draw.ellipse((x,y,x+148,y+148), outline='#b54343', width=5)
                        draw.text((x+23,y+59), 'SIMULATION', fill='#b54343', font_size=17)
                        stamp.thumbnail((900, 1250))
                        stamp.save(out)
                    emit(start, kind, ext, out.read_bytes(), '姓名扰动' if fault else '新增病程',
                         event, e['signed'][:10], status='人工复核' if fault or twin else '正常')
                    if kind == '内镜':
                        image = Path(scratch)/'image.png'
                        media.scope(image, p, {'id':e['accession']})
                        emit(start, '内镜关键帧', '.png', image.read_bytes(), '检查号追溯', event,
                             e['when'][:10], link=e['accession'], status='按检查号核实')
                    if kind == 'CT':
                        stats['series'] += 1
                        for path, geo in media.series(Path(scratch), p, e, 8):
                            emit(start, 'CT 切片', '.dcm', normalize_ct(path.read_bytes(), p),
                                 '新增病程', event, e['when'][:10], status='人工复核' if twin else '正常')

        if i in delayed:
            if i+1 < count:
                progress(i+1, count)
            continue
        # Debiased probes: no patient code in the filename, index or report.
        emit(3, '门诊', '.txt', note('门诊病历', pid='', extra='流水号：'+token('blind', i, seed)), '无编号三项匹配', 'blind',
             status='人工复核' if twin else '按三项匹配')
        if i < 3:
            with TemporaryDirectory() as scratch:
                from PIL import Image
                image = Path(scratch)/'anon.png'
                media.scope(image, p, {'id':token(seed, 'anon', i)})
                with Image.open(image) as im:
                    im.crop((0, 26, 512, 512)).save(image.with_name('crop.png'))
                emit(3, '内镜关键帧', '.png', image.with_name('crop.png').read_bytes(),
                     '无身份图片', 'unresolved', status='持续待关联')
        # Three institutions receive independently keyed correction and replay cases.
        if i < 9:
            same = 'V'+token(seed, 'reused', org)[:8]
            if i < 6:
                emit(3, '门诊', '.txt', note('门诊病历', extra='就诊编号：'+same),
                     '就诊号复用', 'shared', status='人工复核')
            if i < 3:
                emit(3, '门诊', '.txt', note('门诊病历', pid='', born='', extra='就诊编号：'+same),
                     '业务号多候选', 'ambiguous', status='人工复核')
                age = date.fromisoformat(day).year - date.fromisoformat(birth).year
                age -= day[5:] < birth[5:]
                emit(3, '病理', '.txt', note('病理诊断报告', pid='', born='', extra=f'年龄：{age}岁'),
                     '仅年龄无生日', 'age', status='人工复核')
            if i < 3:
                bad = note('门诊病历', born=different_day(birth))
                reason = '生日错误'
            elif i < 6:
                bad = note('门诊病历', sex='女' if p['sex']=='男' else '男')
                reason = '性别冲突'
            else:
                bad = note('门诊病历', name='仿真异名')
                reason = '同号异名'
            wrong = emit(4, '门诊', '.txt', bad, reason, 'correction-v1', status='人工复核')
            corrected = note('门诊病历', extra='更正记录  原单据：'+Path(wrong).stem)
            right = emit(4, '门诊', '.txt', corrected, '更正记录', 'correction-v2', ref=wrong)
            emit(5, '门诊', '.txt', corrected, '重复上传', 'replay', ref=right, status='去重')
            emit(5, '病理', '.txt', note('病理诊断报告', pid='ALT'+token(seed, code)[:8]),
                 '一人多号', 'alt', status='人工复核')
            if i < 3:
                emit(4, '内镜', '.txt', note('电子胃镜检查报告', extra='检查号：'+acc),
                     '分类冲突', 'kind', index_kind='病理', status='分类待确认')
                emit(5, '出院', '.txt', note('出院记录', extra='入院日期：2025-01-15\n出院日期：2025-01-10'),
                     '出入院时间倒置', 'dates', status='质量复核')
                emit(5, '检验', '.txt', note('血常规检验报告', extra='血红蛋白 HGB 1590 g/L'),
                     '检验值异常', 'value', status='质量复核')
                emit(5, '检验', '.txt', note('血常规检验报告', extra='血红蛋白 HGB 13.5 g/dL'),
                     '计量单位换算', 'unit', status='标准化')
                emit(5, '病理', '.txt', note('病理诊断报告', extra='标本号：缺失  检查号：缺失'),
                     '缺少标本号', 'sample', status='资料待关联')
                emit(5, '检验', '.png', b'INVALID PNG '+org.encode(), '损坏文件', 'corrupt', status='隔离')
        if i+1 < count:
            progress(i+1, count)
    for base, rows in tables.items():
        workbook(base/INDEX, sorted(rows, key=lambda r:r['相对路径']))
    stats['indexes'] = len(tables)
    stats['files'] = len(inventory)
    save(private/'answers.json', dict(patients=[{k:p[k] for k in KEYS} for p in people], files=inventory))
    stats['checksums'] = {f.relative_to(root).as_posix():digest(f)
                          for f in sorted(root.rglob('*')) if f.is_file()}
    save(root/'summary.json', stats)
    progress(count, count)


def verify(root, summary):
    def require(ok, why):
        if not ok:
            raise ValueError(why)
    actual = {f.relative_to(root).as_posix():digest(f)
              for base in ('truth','input') for f in (root/base).rglob('*') if f.is_file()}
    require(actual == summary['checksums'], '输入或真值文件丢失、被修改或多出')
    if not (root/'truth').exists():
        require(len(actual)==summary['files']+summary['indexes'], '交付文件数量不符')
        return dict(files=summary['files'], indexes=summary['indexes'], scope='inputs-only')
    truth = json.loads((root/'truth'/'answers.json').read_text('utf8'))
    persons = {p['code']:p for p in truth['patients']}
    require(len(persons) == len(truth['patients']) == summary['people'], '病例数不符')
    records = {r['path']:r for r in truth['files']}
    files = {k[6:] for k in actual if k.startswith('input/') and not k.endswith(INDEX)}
    require(len(records)==len(truth['files'])==summary['files'] and set(records)==files, '逐件归属不完整')
    require(sum('baseline_digest' in r for r in records.values()) == 665, '基线文件数不符')
    require(summary['baseline']==course_links.ARCHIVE, '基线版本不符')
    require(Counter(str(r['round']) for r in records.values())==summary['rounds'], '轮次数量不符')
    require(Counter(p['org'] for p in persons.values())==summary['sites'], '机构人数不符')
    for wave in range(1, 6):
        for org in SITES:
            prefix = f'{wave:02}/{org}/'
            batch = {k[len(prefix):] for k in files if k.startswith(prefix)}
            require(0 < len(batch) <= 1000, prefix)
            if wave in (1, 2, 4):
                book = load_workbook(root/'input'/prefix/INDEX, read_only=True, data_only=True)
                rows = iter(book['报告清单'].values)
                header = next(rows)
                indexed = [dict(zip(header, row)) for row in rows]
                book.close()
                require(len(indexed)==len(batch) and {r['相对路径'] for r in indexed}==batch, prefix)
                require(all(r['医院编码']==org for r in indexed), '索引跨院')
    for path, row in records.items():
        p = persons[row['owner']]
        require(row['org']==p['org'] and path.startswith(f"{row['round']:02}/{p['org']}/"), path)
        require('SIM-' not in path and row['digest']==actual['input/'+path], path)
        if path.endswith('.dcm'):
            ds = dcmread(root/'input'/path, stop_before_pixels=True)
            require((str(ds.PatientName), ds.PatientID, ds.PatientBirthDate, ds.PatientSex)
                    == (p['name'],p['code'],p['born'].replace('-',''),{'男':'M','女':'F'}[p['sex']]), path)
        if 'related' in row:
            pre = records[row['related']]
            require(pre['owner']==row['owner'], '跨患者引用')
            if row['case']=='重复上传':
                require(pre['digest']==row['digest'] and pre['round']<row['round'], '重放不一致')
            if row['case']=='报告后到':
                require(pre['round']==1 and pre['accession']==row['accession'] and row['round']==3, path)
        if row['case']=='无编号三项匹配':
            text = (root/'input'/path).read_text('utf8')
            require('SIM-' not in text and all(p[k] in text for k in ('name','sex','born')), path)
    for org in SITES:
        site = [r for r in records.values() if r['org']==org]
        for case in ('图片先到','报告后到','无身份图片','损坏文件','业务号多候选'):
            require(sum(r['case']==case for r in site)==1, (org, case))
        delayed = next(r['owner'] for r in site if r['case']=='图片先到')
        require([r['case'] for r in site if r['owner']==delayed and r['round']<3]==['图片先到'], '提前暴露患者')
    require(set(persons)=={r['owner'] for r in records.values()}, '缺少患者资料')
    return dict(people=len(persons), files=len(files), deliveries=15, rounds=5,
                indexes=summary['indexes'], baseline=665, verified=True)
