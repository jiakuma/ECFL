"""Batch detail derived from currently visible sources. Persist only aggregate check results."""
import json
from collections import Counter, defaultdict


def build(c, session, task, snapshot, save):
    files = {item['mid']: item for item in task['items']}
    reviewer = session['review']
    assets = {a['mid']:a for a in snapshot['catalog']['rows']} if snapshot else {}
    cells, logs = defaultdict(list), []
    specs = {d['code']:d for d in snapshot['spec']} if snapshot else {}
    if snapshot:
        for p in snapshot['people']:
            for cell in p['rows']:
                cells[cell['rid']].append(cell)
    changes, links, visible = [], [], {}
    ids = json.dumps(list(files))
    rows = c.execute("""SELECT m.id,m.created,m.patient_id,m.evidence,m.digest,r.id rid,r.parsed,r.fields,
        r.digest reviewed,r.person,h.material held FROM materials m
        LEFT JOIN reviews r ON r.material=m.id AND r.org=m.org
        LEFT JOIN material_holds h ON h.material=m.id
        WHERE m.id IN (SELECT value FROM json_each(?)) AND m.org=? AND (m.actor=? OR ?)""",
        (ids,session['org'],session['actor'],reviewer))
    for r in rows:
        mid, rid = r['id'], r['rid']
        item = files[mid]
        a = assets.get(mid)
        meta = json.loads(r['evidence'] or '{}')
        item.update(at=r['created'],system=(meta.get('origin') or {}).get('system') or meta.get('dept') or '文件导入',
                    path=meta.get('path') or item['title'],day=meta.get('day'),index=meta.get('index'),
                    row=meta.get('row'),parsed=bool(r['parsed']),fields=[])
        if item['state'] in ('已隔离','已排除') or not r['patient_id'] or r['held'] or not r['parsed'] or r['reviewed']!=r['digest'] or not (reviewer or a):
            continue
        person = json.loads(r['person'] or '{}')
        if person.get('id')!=r['patient_id']:
            continue
        visible[rid]=mid
        parsed=json.loads(r['parsed'])
        item.update(patient=person.get('name'),code=person.get('code'),method=parsed.get('method'),
                    flags=parsed.get('flags',[]),preview='reviews/'+str(rid)+'/original' if reviewer else
                    ('imaging/' if item['title'].lower().endswith('.dcm') else 'registry/original/')+
                    f"{r['patient_id']}/{rid}/{item['version']}")
        initial=parsed.get('fields',[])
        for pos,f in enumerate(json.loads(r['fields'] or '[]')):
            old=initial[pos] if pos<len(initial) and initial[pos].get('key')==f['key'] else {}
            raw=old.get('raw',old.get('value',''))
            before=old.get('value','')
            value=f.get('value','')
            unit=f.get('unit','')
            raw_unit=old.get('original_unit') or old.get('unit','')
            method='复核修订' if old and before!=value else '单位规范' if raw_unit!=unit else '字段提取'
            item['fields'].append(dict(label=f['key'],raw=raw,unit=raw_unit,source=f.get('source','')))
            changes.append(dict(mid=mid,label=f['key'],raw=raw,before=before,value=value,unit=unit,
                                rawUnit=raw_unit,method=method,source=f.get('source',''),
                                changed=bool(old and (before!=value or raw!=value or raw_unit!=unit)),
                                state=item['state']))
        for field in cells[rid]:
            rule=specs[field['code']]
            changes.append(dict(mid=mid,label=rule['label'],raw=field['raw'],before=field['raw'],
                                value=field['value'],rawUnit='',unit=field['unit'],source=field['source'],
                                method='字典提取',changed=field['value']!=field['raw'],
                                state='已核对' if field['closed'] else field['state']))
            for log in field['logs']:
                logs.append(dict(mid=mid,action=rule['label']+(' · 已核对' if log['closed'] else ' · 重新打开'),
                                 actor=log['actor'],created=log['created'],note=log['note']))
        if a and a['image']:
            links.append(dict(mid=mid,paired=a['pair'],sites=[x['key'] for x in a['sites']],
                              samples=[x['tube'] for x in a['paths']],labels=a['labels'],reason=a['linkProblem']))
    if snapshot:
        for p in snapshot['people']:
            for e in p['events']:
                first=next((x['material'] for x in e['reports']+e['frames'] if x['id'] in visible),None)
                if first:
                    for log in e['logs']:
                        logs.append(dict(mid=first,action=e['domain']+(' · 已核对' if log['closed'] else ' · 重新打开'),
                                         actor=log['actor'],created=log['created'],note=log['note']))
        subjects={a[k]:a['mid'] for a in assets.values() if a['id'] in visible
                  for k in ('subject','examSubject') if a.get(k)}
        for log in snapshot['catalog']['logs']:
            if log['subject'] in subjects:
                logs.append(dict(mid=subjects[log['subject']],action=log['action'],actor=log['actor'],
                                 created=log['created'],note=log['note']))
    for h in c.execute("""SELECT review,version,action,actor,created,note FROM review_history
        WHERE review IN (SELECT value FROM json_each(?)) ORDER BY id DESC""",(json.dumps(list(visible)),)):
        logs.append(dict(mid=visible[h['review']],action=h['action']+' V'+str(h['version']),
                         actor=h['actor'],created=h['created'],note=h['note']))
    logs.sort(key=lambda x:x['created'],reverse=True)
    summary=dict(files=len(files),parsed=sum(i['parsed'] for i in files.values()),
                 published=task['states'].get('已发布',0),problems=len(task['issues']),
                 dictionary=snapshot['version'] if snapshot else None,
                 changed=sum(x['changed'] for x in changes),paired=sum(x['paired'] for x in links),
                 issues=Counter(i['category'] for i in task['issues']))
    versions=[dict(version=v['version'],at=v['created'],**json.loads(v['summary'])) for v in
              c.execute('SELECT * FROM governance_versions WHERE task=? ORDER BY version DESC',(task['id'],))]
    if save:
        version=len(versions)+1
        c.execute('INSERT INTO governance_versions(task,version,summary) VALUES(?,?,?)',
                  (task['id'],version,json.dumps(summary)))
        versions.insert(0,dict(version=version,at=c.execute('SELECT CURRENT_TIMESTAMP').fetchone()[0],**summary))
    return dict(task=task,changes=changes,logs=logs,links=links,summary=summary,versions=versions)
