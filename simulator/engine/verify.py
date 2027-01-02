"""Validate independent relationships, files, injected defects and series geometry."""
from pathlib import Path
from collections import defaultdict,Counter
import json
from openpyxl import load_workbook
from pydicom import dcmread
from PIL import Image
from pypdf import PdfReader
from .export import digest,ERRORS
from .checks import check,features
from .render import plain
from . import clinical_render

def readlines(f):
    with f.open(encoding='utf8') as stream:
        for line in stream:yield json.loads(line)

def require(condition,description):
    if not condition:raise ValueError('校验未通过 '+str(description))

def clinical_checks(p):
    previous={}
    for e in p['events']:
        ident=e['id']
        if 'panel' not in e:
            require(e['sections'] and all(k and v for k,v in e['sections']),ident)
            if e['kind']=='病理' and e.get('impression'):
                text=e['impression']
                if e['fields']['标本类型']=='活检标本':
                    require('pT' not in text and '切缘' not in text,ident)
                for stage,layer in [('T1a','黏膜肌层'),('T1b','黏膜下层'),('T2','固有肌层'),('T3','外膜')]:
                    if stage in e['fields']['病理诊断']:
                        require(stage in text and '浸润至'+layer in text,ident)
                if 'N0' in text:require('区域淋巴结转移 0/' in text,ident)
                if 'N1' in text:require('区域淋巴结转移 1/' in text,ident)
            continue
        require(e['ordered']<=e['when']<=e['received']<=e['signed']<=e['available'],ident)
        rows={l['英文简称']:l for l in e['labs']}
        require(len(rows)==len(e['labs'])==dict(CBC=23,BIO=10,COAG=6,TUM=8)[e['panel']],ident)
        for key,row in rows.items():
            require((row['上次结果'],row['上次日期'])==previous.get(key,('','')),ident)
            if row['异常标记']=='复查':continue
            previous[key]=(row['原始结果'],e['when'][:10])
            if row['原始单位']=='g/dL':
                require(abs(float(row['原始结果'])*10-float(row['结果']))<.001,ident)
            if row['结果'].startswith('<'):continue
            n=float(row['结果'])
            expected='↓' if row['参考下限'] and n<float(row['参考下限']) else '↑' if n>float(row['参考上限']) else ''
            require(row['异常标记']==expected,ident)
        if e['panel']=='CBC':
            def val(k):return float(rows[k]['结果'])
            names=('NEUT','LYM','MONO','EO','BASO')
            require(abs(sum(val(k+'%') for k in names)-100)<.001,ident)
            require(all(abs(val(k+'%')*val('WBC')/100-val(k+'#'))<.0051 for k in names),ident)

def verify(folder,deep=True):
    root=Path(folder)
    summary=json.loads((root/'summary.json').read_text('utf8'))
    if summary['profile']=='identity':
        from .identity import verify as verify_identity
        return verify_identity(root,summary)
    if summary['profile']=='governance':
        from . import governance
        return governance.verify(root)
    for f,sha in summary['checksums'].items():require(digest(root/f)==sha,f)
    src=root/'input'
    truth=root/'truth'
    scale=summary['profile']=='scale'
    pats=readlines(src/'records.jsonl' if scale else truth/'patients.jsonl')
    targets=readlines(truth/'targets.jsonl')
    keys=set();events={};count=0;expected=Counter()
    for p,y in zip(pats,targets,strict=True):
        code=p['code']
        require(code==y['code'] and code not in keys,code)
        keys.add(code)
        if scale:p['truth']=y
        if summary['profile']=='clinical':clinical_checks(p)
        require(not check(p) and features(p)==y['eligible'],code)
        count+=len(p['events'])
        if not scale:
            for ev in p['events']:
                require(ev['id'] not in events,ev['id'])
                events[ev['id']]=(p,ev)
    require(len(keys)==summary['people'] and count==summary['events'],'人数与事件数')
    if scale:return dict(people=len(keys),events=count,checked='scale')
    indexes=defaultdict(list)
    labs=Counter()
    for f in src.glob('*/00_批次汇总.xlsx'):
        wb=load_workbook(f,read_only=True)
        for title in ['报告清单','检验明细']:
            rows=iter(wb[title].values)
            header=next(rows)
            for row in rows:
                d=dict(zip(header,row))
                if title=='报告清单':
                    indexes[f.parent.name+'/'+d['相对路径']].append(d)
                else:
                    labs[d['事件编号'],d['英文简称'],str(d['结果']),d['单位'] or '']+=1
        wb.close()
    expected_labs=Counter((e['id'],l['英文简称'],l['结果'],l['单位']) for _,e in events.values() for l in e.get('labs',[]))
    require(labs==expected_labs,'检验表')
    series=defaultdict(list);sops=set();reports=Counter();files=set()
    for r in readlines(truth/'files.jsonl'):
        path=r['path'];f=src/path;fault=r['fault'];idx=indexes.pop(path,[])
        require(f.resolve().is_relative_to(src.resolve()),path)
        p,e=events[r['event']]
        require(r['code']==p['code'] and r['org']==p['org'],path)
        if fault:expected[fault]+=1
        if r['kind']==e['kind']:reports[r['event']]+=1
        require(len(idx)==(2 if fault=='duplicate' else 0 if fault=='unindexed' else 1),path)
        if idx:
            d=idx[0]
            for key,value,exc in [('患者ID',p['code'],'unknown'),('姓名',p['name'],'identity'),('医院编码',p['org'],'hospital'),('报告日期',e['signed'][:10],'date')]:
                require((d[key]!=value)==(fault==exc),path+' '+key)
            require(d['事件编号']==e['id'] and d['首次可见时间']==e['available'],path)
        if fault=='missing':
            require(not f.exists(),path)
            continue
        require(path not in files and f.is_file() and digest(f)==r['digest'],path)
        files.add(path)
        if f.suffix=='.txt':
            t=f.read_text('utf8')
            if fault in ('stay','sample','name'):
                require(t!=plain(p,e),path)
                if fault=='stay':require('入院日期：'+e['fields']['出院日期'] in t,path)
                if fault=='name':require('姓名：报告异名' in t,path)
                if fault=='sample':require('标本号：'+p['specimens'][0]['id'] in t,path)
            else:require(t==(clinical_render.plain if summary['profile']=='clinical' else plain)(p,e),path)
        if f.suffix=='.pdf' and deep:
            for page in PdfReader(f).pages:
                t=page.extract_text().replace(' ','')
                require(e['id'] in t and p['name'] in t and e['signed'][:10] in t,path)
                if summary['profile']=='clinical':require('合成数据' in t,path)
            if e.get('impression'):
                printed=''.join(page.extract_text() for page in PdfReader(f).pages)
                require(''.join(e['impression'].split()) in ''.join(printed.split()),path+' 诊断不完整')
        if f.suffix=='.png':
            if fault=='corrupt':require(f.read_bytes().startswith(b'INVALID IMAGE'),path)
            else:
                with Image.open(f) as im:im.verify()
        if f.suffix=='.dcm':
            ds=dcmread(f)
            require(ds.PatientID==p['code'] and ds.SOPInstanceUID not in sops,path)
            require(ds.StudyDate==e['when'][:10].replace('-','') and ds.SOPInstanceUID==r['geometry']['sop'],path)
            require(ds.SeriesInstanceUID==r['geometry']['series'] and ds.StudyInstanceUID==r['geometry']['study'],path)
            if deep:require(ds.pixel_array.shape==(ds.Rows,ds.Columns),path)
            sops.add(ds.SOPInstanceUID);series[ds.SeriesInstanceUID].append((int(ds.InstanceNumber),float(ds.ImagePositionPatient[2])))
    require(not indexes and reports==Counter({k:1 for k in events}),'报告覆盖')
    require(files=={f.relative_to(src).as_posix() for f in src.rglob('*') if f.is_file() and f.suffix!='.xlsx'},'文件清单')
    require(dict(expected)==summary['errors'],'异常计数')
    require(len(series)==summary['series'],'序列计数')
    for key,parts in series.items():
        require(sorted(parts)==[(j+1,3*j) for j in range(summary['config']['slices'])],key)
    return dict(people=len(keys),events=count,files=len(files),series=len(series),labs=sum(labs.values()),faults=sum(expected.values()),deep=deep)
