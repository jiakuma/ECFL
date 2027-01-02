"""Local evidence extraction. An observation never replaces its source string."""
import re,io,unicodedata
from datetime import date
from pathlib import Path
from .ocr import read

DICT_VERSION='ECFL-LAB-2'
def lab_units():
    import json
    return json.loads(Path(__file__).with_name('lab_dictionary.json').read_text('utf8'))

def normalize(t):
    t=unicodedata.normalize('NFKC',str(t))
    t=re.sub(r'(?<=[\u4e00-\u9fff]) (?=[\u4e00-\u9fff])','',t)
    t=re.sub(r'(?<=\d)\s*一\s*(?=\d)','-',t)
    return t.strip()

def mask(t,p):
    for value in (p['name'],p['code']):
        if not value:continue
        t=re.sub(r'\s*'.join(map(re.escape,value)),'[隐藏]',t,flags=re.I)
    t=re.sub(r'(姓名|医师|医师签名|医生|联系人|住址|地址|电话|病案号|住院号|门诊号|登记号|标本号|病理号|检查号|身份证号)\s*[:.]?[^\n]{1,80}',r'\1 [隐藏]',t)
    return re.sub(r'(?<!\d)(?:\d{17}[0-9Xx]|1\d{10})(?!\d)','[隐藏]',t)

def text_of(r):
    m=r['meta']
    if m.get('mirror'):return m['mirror'],'配套文本'
    if m.get('kind') in ('内镜关键帧','CT 切片'):return '','影像索引'
    ext=Path(r['filename']).suffix.lower()
    data=r['original']
    if ext in ('.png','.jpg','.jpeg'):return read(data),'Windows OCR'
    if ext=='.pdf':
        from pypdf import PdfReader
        import pypdfium2 as pdfium
        reader=PdfReader(io.BytesIO(data))
        parts=[]
        for i,page in enumerate(reader.pages):
            t=page.extract_text()
            if not t.strip():
                with pdfium.PdfDocument(data) as pdf:
                    img=pdf[i].render(scale=2).to_pil()
                    out=io.BytesIO()
                    img.save(out,format='PNG')
                    t=read(out.getvalue())
            parts.append(f'第 {i+1} 页\n'+t)
        return '\n'.join(parts),'PDF 文本 / OCR'
    if ext=='.docx':
        from docx import Document
        doc=Document(io.BytesIO(data))
        return '\n'.join([p.text for p in doc.paragraphs]+['  '.join(v.text for v in row.cells) for tbl in doc.tables for row in tbl.rows]),'Word'
    if ext=='.xlsx':
        from openpyxl import load_workbook
        wb=load_workbook(io.BytesIO(data),read_only=True,data_only=True)
        lines=[]
        for sheet in wb:
            for i,row in enumerate(sheet.values,1):
                if len(lines)>=5000:raise ValueError('sheet exceeds limit')
                lines.append(sheet.title+' '+str(i)+'  '+'  '.join(str(v or '') for v in row))
        wb.close()
        return '\n'.join(lines),'Excel'
    if ext=='.txt':return data.decode('utf-8-sig'),'文本'
    if ext=='.dcm':return '\n'.join(k+'：'+str(v) for k,v in m.get('dicom',{}).items()),'DICOM 标签'
    raise ValueError('unsupported')

IMPRESSION_TITLES={'病理诊断','内镜诊断','影像诊断','检查结论','诊断意见','出院诊断','检查所见','补充意见','影像意见'}

def impression_at(lines,i):
    """Join wrapped text and numbered items until the next section or footer."""
    title=lines[i].strip('【】 :')
    if title not in IMPRESSION_TITLES:return
    parts=[]
    for j in range(i+1,min(i+21,len(lines))):
        line=lines[j]
        if not line or line.strip('【】 :') in IMPRESSION_TITLES:break
        if re.match(r'^(?:【|第\s*\d+\s*页|报告医师|审核医师|报告时间|报告日期|备注|建议|出院情况|随访安排|后续安排|补充记录|免疫组化|病理结构化字段|影像结构化字段|内镜结构化字段|签名|医生签名|检查技术|诊断依据|临床资料|病理号|检验者)',line):break
        if parts and not re.match(r'^\d{1,2}[、.]\s*',line) and parts[-1].endswith('。') and len(line)<12 and not line.endswith('。'):break
        parts.append(line)
    if parts:
        yield title,'\n'.join(parts),f'L{i+2}' if len(parts)==1 else f'L{i+2}–L{i+1+len(parts)}'

def extract(r):
    if 'document' in r:
        from .documents import projection
        text,method=projection(r['document'])
        if r['meta'].get('mirror'):text,method=r['meta']['mirror'],'配套文本'
        elif r['meta'].get('kind') in ('内镜关键帧','CT 切片'):text,method='','影像索引'
    else:
        text,method=text_of(r)
    person=r['person'] or dict(name='',code='')
    if len(text)>300000:raise ValueError('document too long')
    m=r['meta']
    lines=[normalize(t) for t in text.splitlines()]
    fields=[];flags=[]
    def add(k,v,where,unit='',raw=None):
        val=normalize(v)
        if not val or val in ('—','——','--'):return
        raw=str(raw if raw is not None else v)
        if any(x['key']==k and x['value']==val for x in fields):return
        fields.append(dict(key=k,value=val,source=where,unit=unit,raw=raw))
    if m.get('kind'):add('报告类型',m['kind'],'索引')
    if m.get('day'):add('报告日期',m['day'],'索引')
    if m.get('stage'):add('诊疗阶段',m['stage'],'索引')
    if m.get('age'):add('记录年龄',m['age'],'索引','岁')
    from .lab_table import parse_table
    units=lab_units() if m.get('labs') or m.get('kind')=='检验' else {}
    table_lines=[unicodedata.normalize('NFKC',s).strip() for s in text.splitlines()] if units else []
    observations=m.get('labs') or list(parse_table(table_lines,units))
    if method=='Windows OCR' and units and not m.get('labs'):flags.append('扫描检验结果及单位待人工核对')
    if m.get('kind')=='检验' and not observations:flags.append('检验表待人工核对')
    for lab in observations:
        unit=normalize(lab.get('单位') or '').replace('μ','µ').replace('／','/')
        start=len(fields)
        where='检验明细 第'+str(lab['row'])+'行' if m.get('labs') else 'L'+str(lab['row'])
        add(lab['标准字段'],lab['结果'],where,unit,lab.get('原始结果') or lab['结果'])
        if len(fields)>start:
            code=lab['英文简称']
            spec=units.get(code,{})
            if spec.get('unit')!=unit or spec.get('name')!=lab['标准字段']:flags.append('检验字典不匹配')
            fields[-1].update(code=code,dictionary=DICT_VERSION,original_unit=lab.get('原始单位') or lab.get('单位'),
                 original_range=lab.get('原始范围'),abnormal=lab.get('异常标记'),
                 lower=lab.get('参考下限'),upper=lab.get('参考上限'))
    found_name=False
    for i,t in enumerate(lines):
        where=f'L{i+1}'
        name=re.search(r'姓\s*名\s*[:.]\s*([\u4e00-\u9fa5]{2,4}?)(?=\s|性别|$)',t)
        if name:
            found_name=True
            if person['name'] and name[1]!=person['name']:flags.append('姓名与患者不符')
        if person['code'] and '登记号' in t:
            reg=re.search(r'EC[-一]SCR[-一]\d+',t.replace(' ',''))
            if reg:
                code=reg[0].replace('一','-')
                if len(code)!=len(r['person']['code']):flags.append('登记号识别不完整')
                elif code!=r['person']['code']:flags.append('登记号冲突')
        if re.search(r'(检查|报告|诊断|病理|采样|筛查)\s*(时间|日期)',t):
            dt=re.search(r'报告\s*(?:时间|日期)\s*:?\s*(20\d\d-\d\d-\d\d)',t)
            comparable=bool(dt) or not any(re.search(r'报告\s*(时间|日期)',s) for s in lines)
            dt=dt or re.search(r'(20\d\d-\d\d-\d\d)',t)
            if dt:
                try:date.fromisoformat(dt[1])
                except ValueError:flags.append('日期格式异常')
                if comparable and m.get('day') and dt[1]!=m['day']:flags.append('日期与索引不符')
                add('原文日期',dt[1],where)
        for pair in re.split(r'\s{2,}',t):
            match=re.fullmatch(r'([^:]{1,22}):\s*(.{1,350})',pair)
            if match and not re.search(r'姓名|医师|医生|电话|地址|[证单]号|号$|签名|联系人',match[1]):
                add(match[1].strip(),match[2],where)
        for key,body,source in impression_at(lines,i):add(key,body,source)
        lab=re.match(r'^(.{1,40}?)\s{2,}([<>]?\d+(?:\.\d+)?)\s+[↑↓]?\s*(\S+)\s+',t)
        if lab and m.get('kind')=='检验' and not observations:
            add('检验::'+lab[1],lab[2],where,lab[3].replace('μ','µ'))
    if method!='影像索引' and not found_name:flags.append('未核对姓名')
    if not m.get('day') and not any(v['key']=='原文日期' for v in fields):flags.append('缺少报告日期')
    if not fields:flags.append('未提取字段')
    if person['code'] and m.get('code') and m['code']!=person['code']:flags.append('编号变更')
    from .consistency import admission_flags
    flags.extend(admission_flags(text))
    from .model import suggestions
    masked='\n'.join(mask(t,person) for t in lines)
    try:
        for k,v,source in (suggestions(masked) if r['person'] else []):
            previous=len(fields)
            add(k,v,source)
            if len(fields)>previous:
                fields[-1]['origin']='本地模型'
                flags.append('模型候选待核对')
    except Exception:
        flags.append('模型不可用，保留规则结果')
    return dict(text=text,method=method,fields=fields,flags=list(dict.fromkeys(flags)),masked=masked)
