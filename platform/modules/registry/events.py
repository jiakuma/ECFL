"""Build patient-scoped clinical timepoints from live, authorized publications."""
from collections import Counter, defaultdict
from datetime import datetime
from hashlib import sha256
import json

DOMAINS = {
    '检验':'检验', 'CT':'CT', 'CT 切片':'CT', '内镜':'内镜', '内镜关键帧':'内镜',
    '病理':'病理', '补充报告':'病理', '手术':'治疗', '治疗记录':'治疗',
    '随访':'随访', '结局记录':'随访',
}

def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                             separators=(',', ':')).encode()).hexdigest()

def date_value(value):
    try:
        if not isinstance(value,str) or len(value)<16:return None
        dt = datetime.fromisoformat(value)
        return dt if not dt.tzinfo else None
    except (TypeError, ValueError):
        return None

def order(source):
    try:
        return int(source['dicom'].get('InstanceNumber',source['id']))
    except (TypeError,ValueError):
        return source['id']

def spatial(items,issues):
    positions={}
    groups=defaultdict(list)
    for r in items:
        if r['media']:groups[r['dicom'].get('SeriesInstanceUID')].append(r)
    for series in groups.values():
        # Legacy indexes did not record geometry. Preserve their original instance order.
        if not any('ImageOrientationPatient' in r['dicom'] or r.get('origin') for r in series):continue
        try:
            from math import isfinite
            orientation=series[0]['dicom']['ImageOrientationPatient']
            a,b,c,d,e,f=orientation
            normal=(b*f-c*e,c*d-a*f,a*e-b*d)
            if abs(sum(n*n for n in normal)-1)>.001:raise ValueError()
            offsets=[]
            for r in series:
                tags=r['dicom']
                if tags['ImageOrientationPatient']!=orientation:raise ValueError()
                xyz=tags['ImagePositionPatient']
                z=sum(u*v for u,v in zip(normal,xyz,strict=True))
                if not isfinite(z):raise ValueError()
                offsets.append((z,r['id']))
            offsets.sort()
            gaps=[round(y[0]-x[0],3) for x,y in zip(offsets,offsets[1:])]
            if 0 in gaps:issues.add('空间位置重复')
            if len(set(gaps))>1:issues.add('层间距异常或缺层')
            for z,key in offsets:positions[key]=z
        except (TypeError,KeyError,ValueError):issues.add('空间信息不足或方向冲突')
    return positions

def domain(r):
    if r['media']:
        if r['kind']=='内镜关键帧':return '内镜'
        if r['dicom'].get('Modality')=='CT' or r['kind']=='CT 切片':return 'CT'
        return '其他影像'
    return DOMAINS.get(r['kind'],'临床')

def timepoints(org, pid, sources, readable):
    # Explicit events are scoped to a patient and an import batch. An accession
    # can supplement a missing event only when it identifies one event.
    anchors = defaultdict(set)
    studies = defaultdict(set)
    for r in sources:
        if not r['event'].startswith('doc-'):
            if r['accession']:anchors[domain(r),r['accession']].add(r['event'])
            study=r['dicom'].get('StudyInstanceUID')
            if study:studies[domain(r),study].add(r['event'])
    groups=defaultdict(list)
    for r in sources:
        key=r['event']
        if key.startswith('doc-'):
            accession=r['accession']
            study=r['dicom'].get('StudyInstanceUID')
            candidates=set()
            if accession:candidates.update(anchors[domain(r),accession])
            if study:candidates.update(studies[domain(r),study])
            if len(candidates)==1:key=next(iter(candidates))
            elif not candidates:
                if accession:key='accession/'+accession
                elif study:key='study/'+study
        groups[domain(r),key].append(r)
    events=[]
    digests=Counter(r['digest'] for r in sources if r['media'])
    instances=Counter(r['dicom'].get('SOPInstanceUID') for r in sources if r['media'])
    orders=Counter((r['dicom'].get('SeriesInstanceUID'),order(r)) for r in sources
                   if r['media'] and r['dicom'].get('InstanceNumber'))
    for (kind,key),items in groups.items():
        reports,frames,issues=[],[],set()
        positions=spatial(items,issues) if kind=='CT' else {}
        items.sort(key=lambda r:(r['media'],r['dicom'].get('SeriesInstanceUID',''),positions.get(r['id'],order(r)),r['id']))
        main=items[0]
        for attr,label in [('accession','检查号冲突'),('encounter','就诊号冲突')]:
            if len({r[attr] for r in items if r[attr]})>1:issues.add(label)
        if len({r['dicom'].get('StudyInstanceUID') for r in items if r['dicom'].get('StudyInstanceUID')})>1:
            issues.add('检查标识冲突')
        days=set()
        for r in items:
            at,seen,signed=map(date_value,(r['when'],r['available'],r['signed']))
            if not at or not seen:issues.add('时间缺失或无效')
            if r['signed'] and not signed:issues.add('签发时间无效')
            if at:days.add(at.date().isoformat())
            if (at and seen and seen<at) or (signed and ((seen and signed>seen) or (at and signed<at))):
                issues.add('时间顺序冲突')
            entry=dict(id=r['id'],version=r['version'],material=r['material'],kind=r['kind'],
                       title=r['title'],at=r['when'],available=r['available'],signed=r['signed'],
                       day=r['day'],stage=r['stage'],accession=r['accession'],encounter=r['encounter'],
                       event=r['event'])
            if not r['media']:
                reports.append(entry)
                continue
            tags=r['dicom']
            uid=tags.get('SOPInstanceUID')
            if digests[r['digest']]>1 or (uid and instances[uid]>1):issues.add('重复影像')
            if tags.get('SeriesInstanceUID') and tags.get('InstanceNumber') and orders[tags['SeriesInstanceUID'],order(r)]>1:
                issues.add('序列内切片序号重复')
            if tags.get('StudyDate') and at and tags['StudyDate']!=at.strftime('%Y%m%d'):
                issues.add('影像日期冲突')
            if kind=='CT' and not tags.get('SeriesInstanceUID'):issues.add('序列标识缺失')
            ok=readable(r)
            if not ok:issues.add('影像无法读取')
            frames.append(dict(entry,series=tags.get('SeriesInstanceUID',''),order=order(r),readable=ok))
        if len(days)>1:issues.add('发生日期冲突')
        if frames and not reports:issues.add('影像缺少报告')
        if kind in ('CT','内镜'):
            if reports and not frames:issues.add('报告缺少影像')
            if len(reports)>1:issues.add('同一检查有多份报告')
        if frames and key.startswith('doc-'):issues.add('缺少关联标识')
        if kind=='其他影像':issues.add('影像类型待核对')
        if any(len(anchors[kind,r['accession']])>1 for r in items):issues.add('检查号对应多个事件')
        if any(len(studies[kind,r['dicom'].get('StudyInstanceUID')])>1 for r in items):
            issues.add('影像归属冲突')
        # A disputed association is visible to reviewers, never counted as a confirmed pair.
        point=dict(id=fingerprint([org,pid,kind,key])[:24],event=key,domain=kind,
                   stage=main['stage'],at=main['when'],day=main['day'],encounter=main['encounter'],
                   accession=main['accession'],reports=reports,frames=frames,issues=sorted(issues),
                   paired=bool(reports and frames and not issues))
        point['revision']=fingerprint([point,[(r['material'],r['digest']) for r in items]])
        events.append(point)
    return sorted(events,key=lambda e:(e['at'] or '',e['event']),reverse=True)
