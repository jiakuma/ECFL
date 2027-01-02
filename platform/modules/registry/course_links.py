"""Enrich only exact, currently visible original publications of the course-16 demo."""
from functools import lru_cache
import json
import os
from pathlib import Path

FILE = Path(__file__).resolve().parents[3]/'data'/'course-16-governance.json'


@lru_cache(maxsize=1)
def index(modified):
    data = json.loads(FILE.read_text('utf8'))
    if data.get('schema')!='course-16-links-v1':
        raise ValueError('不支持的仿真关联清单版本')
    groups = {}
    for row in data['records']:
        groups.setdefault((row['org'],row['code']),[]).append(row)
    return groups


def apply(session, person, sources):
    if (os.getenv('ECFL_CLINICAL_DEMO')!='1' or session.get('research_materials')
            or not person['code'].startswith('SIM-261234-') or not FILE.is_file()):
        return
    records = index(FILE.stat().st_mtime_ns).get((session['org'],person['code']),[])
    visible = {r['digest']:r for r in sources if r['version']==2 and not r.get('origin')}

    for row in records:
        def match(ref, kind):
            r = visible.get(ref['digest'])
            if (r and r['kind']==kind and r['filename']==ref['file']
                    and r['event'].endswith('/'+ref['event']) and r['accession']==ref['accession']
                    and r['encounter']==row['encounter']):
                return r

        exam = match(row['report'],'内镜')
        if not exam:
            continue
        exam['origin'] = dict(system='ENDO',lesions=row['lesions'],collectionNote=row['collectionNote'])
        frame = match(row['frame'],'内镜关键帧')
        if frame and frame['event']==exam['event']:
            frame['origin'] = dict(system='ENDO',frame=row['frame']['frame'],
                                   target=row['frame']['target'],locationSource='仿真定位清单')
        for sample in row['samples']:
            report = match(sample['report'],'病理')
            if not report:
                continue
            text = report.get('source_text','')
            if sample['sample'] not in text or ''.join(sample['quote'].split()) not in ''.join(text.split()):
                continue
            report['origin'] = dict(system='PATH',parent=exam['accession'],
                **{k:sample[k] for k in ('sample','targets','collection','label','quote')})
            report['course_assertion'] = bool(sample['label'])
