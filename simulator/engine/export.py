from pathlib import Path
import hashlib,json,csv,os,zipfile,shutil
from datetime import datetime
from collections import Counter,defaultdict
from copy import deepcopy
from openpyxl import Workbook
from openpyxl.styles import PatternFill,Font,Alignment
from openpyxl.utils import get_column_letter
from . import VERSION
from .facts import person,scenario,HOSPITALS,ROUTES
from .render import render
from .checks import check,features
from . import media,clinical_render
from .narrative import enrich

ERRORS={
 'unknown':'院内编号未登记','identity':'患者身份冲突','hospital':'医院编码不符','missing':'索引缺文件',
 'corrupt':'文件损坏','date':'日期与索引不符','name':'姓名与患者不符','duplicate':'路径重复',
 'unindexed':'文件未列入索引','extension':'不支持此格式','stay':'住院日期冲突','sample':'标本号重复'}
def digest(f):
    with open(f,'rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def jsonline(fp,value):fp.write(json.dumps(value,ensure_ascii=False,separators=(',',':'))+'\n')

def excel(path,tables):
    wb=Workbook();wb.remove(wb.active)
    wb.properties.created=datetime(2025,1,1)
    for title,rows in tables.items():
        if not rows:continue
        sh=wb.create_sheet(title)
        columns=list(rows[0])
        sh.append(columns)
        for row in rows:sh.append([row.get(key,'') for key in columns])
        for cell in sh[1]:
            cell.font=Font(name='Microsoft YaHei',color='FFFFFF',bold=True)
            cell.fill=PatternFill('solid',fgColor='166C62')
            cell.alignment=Alignment(vertical='center')
        sh.row_dimensions[1].height=25
        sh.auto_filter.ref=sh.dimensions;sh.freeze_panes='C2'
        for i,key in enumerate(columns,1):
            sh.column_dimensions[get_column_letter(i)].width=min(74,max(15,len(key)*2+4,max(len(str(r.get(key,''))) for r in rows[:100])+5))
    wb.save(path)

def inject(p,err):
    e=deepcopy(p['events'][0]); alt=deepcopy(p)
    if err=='stay':
        e=next(e for e in alt['events'] if e['kind']=='出院')
        e['fields']['入院日期']=e['fields']['出院日期']
    if err=='sample':
        pre,e=[e for e in alt['events'] if e['kind']=='病理'][:2]
        e['specimen']=e['fields']['标本号']=pre['specimen']
    if err in ('stay','sample') and ERRORS[err] not in check(alt):raise ValueError('Undetected fault')
    return e

def build(dest,count,seed,profile,choices,slices,media_count,progress=print):
    root=Path(dest)
    if root.exists():raise FileExistsError(root)
    if not 1<=count<=(100000 if profile=='scale' else 1200) or not 0<=seed<=999999:raise ValueError('人数或种子超出范围')
    if not 0<=media_count<=count or not 2<=slices<=64:raise ValueError('影像参数无效')
    if profile not in ('clinical','standard','fault','scale') or not choices or not set(choices)<=ROUTES.keys():raise ValueError('无效的路径配置')
    root.mkdir(parents=True)
    truth=root/'truth';truth.mkdir()
    incoming=root/'input';incoming.mkdir()
    summary=dict(version=VERSION,seed=seed,profile=profile,people=count,routes=Counter(),sites=Counter(),
                 types=Counter(),formats=Counter(),errors=Counter(),events=0,labs=0,stays=0,specimens=0,
                 images=0,series=0,indexes=0,config=dict(slices=slices,media_count=media_count,choices=list(choices)))
    packs={};part=Counter()
    def flush(org):
        if org not in packs:return
        folder,tables=packs.pop(org)
        excel(folder/'00_批次汇总.xlsx',tables)
        summary['indexes']+=1
    with (truth/'patients.jsonl').open('w',encoding='utf8',newline='\n') as people, (truth/'files.jsonl').open('w',encoding='utf8',newline='\n') as inventory, (truth/'targets.jsonl').open('w',encoding='utf8',newline='\n') as targets, (incoming/'records.jsonl' if profile=='scale' else truth/'cases.jsonl').open('w',encoding='utf8',newline='\n') as records:
        for i in range(count):
            err=list(ERRORS)[i%len(ERRORS)] if profile=='fault' else ''
            route='surgery' if err in ('stay','sample') else scenario(seed,i,choices)
            p=person(seed,i,route);org=p['org'];code=p['code']
            if profile=='clinical':enrich(p)
            problems=check(p)
            if problems:raise ValueError((code,problems))
            summary['sites'][org]+=1;summary['routes'][route]+=1
            summary['events']+=len(p['events']);summary['specimens']+=len(p['specimens']);summary['stays']+=len(p['stays'])
            summary['labs']+=sum(len(e.get('labs',())) for e in p['events'])
            summary['types'].update(e['kind'] for e in p['events'])
            jsonline(targets,dict(code=code,**p['truth'],eligible=features(p)))
            if profile=='scale':
                jsonline(records,{k:v for k,v in p.items() if k!='truth'})
                jsonline(people,{k:p[k] for k in ('code','org','name','sex','born')})
            else:
                jsonline(people,p)
                bad=inject(p,err) if err else None
                if err:summary['errors'][err]+=1
                jsonline(records,dict(code=code,event=bad['id'] if bad else None,fault=err,expected=ERRORS.get(err,'')))
                projected=sum(1+(slices if e['kind']=='CT' else int(e['kind']=='内镜'))*(i<media_count) for e in p['events'])
                if org in packs and len(packs[org][1]['报告清单'])+projected>850:flush(org)
                if org not in packs:
                    part[org]+=1
                    packs[org]=(incoming/f'{org}-{part[org]:02d}',{'患者清单':[],'报告清单':[],'检验明细':[]})
                folder,tables=packs[org]
                patient={'医院编码':org,'医院':p.get('hospital',HOSPITALS[org]),'患者ID':code,'姓名':p['name']}
                tables['患者清单'].append(dict(patient,性别=p['sex'],出生日期=p['born']))
                directory=folder/code;directory.mkdir(parents=True)
                def record(file,event,kind,issue='',geometry=None):
                    relative=file.relative_to(folder).as_posix()
                    meta=dict(patient,报告类型=kind,文件名=file.name,报告日期=event['signed'][:10],相对路径=relative,
                              就诊编号=event['visit'],事件编号=event['id'],发生时间=event['when'],签发时间=event['signed'],首次可见时间=event['available'])
                    if profile=='clinical':
                        meta.update(诊疗阶段=event['stage'],单据名称=event['title'],流水号=event['accession'],申请科室=event['requester'],
                                    标本类型=event.get('material',event['fields'].get('标本类型','')),接收时间=event.get('received',''))
                    if issue=='unknown':meta['患者ID']='NOT-REGISTERED'
                    elif issue=='identity':meta['姓名']='索引异名'
                    elif issue=='hospital':meta['医院编码']='H99'
                    elif issue=='date':meta['报告日期']='2010-01-01'
                    if issue!='unindexed':tables['报告清单'].append(meta)
                    if issue=='duplicate':tables['报告清单'].append(dict(meta))
                    jsonline(inventory,dict(code=code,org=org,event=event['id'],kind=kind,path=file.relative_to(incoming).as_posix(),
                              digest=digest(file) if file.exists() else None,fault=issue,geometry=geometry))
                    if file.exists():summary['formats'][file.suffix]+=1
                for j,orig in enumerate(p['events']):
                    fault=err if bad and orig['id']==bad['id'] else ''
                    e=bad if fault else orig
                    ext='.txt' if fault else ('.png' if j==1 else '.pdf' if j%3==0 else '.txt')
                    if profile=='clinical':ext=clinical_render.extension(p,e,i)
                    if fault=='extension':ext='.xyz'
                    if fault=='corrupt':ext='.png'
                    file=directory/(e['id']+ext)
                    if fault=='corrupt':file.write_bytes(b'INVALID IMAGE '+code.encode())
                    elif fault=='extension':file.write_text('UNSUPPORTED FORMAT '+code,encoding='utf8')
                    elif profile=='clinical':clinical_render.render(file,p,e)
                    elif fault!='missing':render(file,dict(p,name='报告异名') if fault=='name' else p,e)
                    record(file,e,e['kind'],fault)
                    for lab in e.get('labs',[]):
                        tables['检验明细'].append(dict(patient,事件编号=e['id'],报告日期=e['signed'][:10],**lab))
                    if i<media_count and e['kind']=='内镜':
                        file=directory/(e['id']+'-scope.png')
                        media.scope(file,p,e);record(file,e,'内镜关键帧');summary['images']+=1
                    if i<media_count and e['kind']=='CT':
                        summary['series']+=1
                        for f,geo in media.series(directory,p,e,slices):
                            record(f,e,'CT 切片',geometry=geo);summary['images']+=1
            if (i+1)%max(1,count//10)==0 or i+1==count:progress(i+1,count)
    for org in list(packs):flush(org)
    if profile=='scale':summary['formats']['.jsonl']=1
    summary['checksums']={f.relative_to(root).as_posix():digest(f) for f in [*truth.glob('*.jsonl'),*incoming.rglob('*.xlsx'),*incoming.glob('*.jsonl')]}
    (root/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),'utf8')
    return summary
