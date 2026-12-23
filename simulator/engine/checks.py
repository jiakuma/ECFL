from datetime import datetime,date
from collections import Counter

def check(p):
    errors=[]
    def test(ok,tag):
        if not ok:errors.append(tag)
    events={e['id']:e for e in p['events']}
    test(len(events)==len(p['events']),'事件号重复')
    test(list(events.values())==sorted(events.values(),key=lambda e:(e['when'],e['id'])),'事件顺序异常')
    for e in events.values():
        test(e['visit'] in p['visits'] and p['visits'][e['visit']]<=e['when'],'就诊关系异常')
        test(datetime.fromisoformat(e['when'])<=datetime.fromisoformat(e['signed'])<=datetime.fromisoformat(e['available']),'可见时间逆序')
        if e['parent']:
            test(e['parent'] in events and events[e['parent']]['when']<=e['when'],'上游事件异常')
        if e['kind']=='病理':
            parent=events.get(e['parent'],{})
            test(parent.get('kind') in ('内镜','手术'),'取材来源异常')
            test(('切除' in e['fields']['标本类型'])==(parent.get('kind')=='手术'),'取材方式冲突')
        if e['kind']=='补充报告':
            test(events.get(e['parent'],{}).get('specimen')==e.get('specimen'),'补充报告归属错误')
        if e['kind']=='随访':
            relapse=any(x['type']=='复发' and x['when']<=e['when'] for x in p['truth']['outcomes'])
            test(relapse==(e['fields']['复发状态']=='已确认'),'复发状态冲突')
        if e['kind']=='检验':
            test(len({x['英文简称'] for x in e['labs']})==len(e['labs']),'重复检验字段')
    biopsies=[e['specimen'] for e in events.values() if e['kind']=='病理']
    test(len(set(biopsies))==len(biopsies),'标本号重复')
    test(set(biopsies)=={s['id'] for s in p['specimens']},'标本清单不匹配')
    for s in p['specimens']:
        e=events.get(s['report'],{})
        test(e.get('parent')==s['source'] and e.get('specimen')==s['id'] and e['fields']['标本号']==s['id'],'病理关联异常')
    for stay in p['stays']:
        end=next(e for e in events.values() if e['visit']==stay['visit'] and e['kind']=='出院')
        fields=end['fields']
        start=stay['start']
        test(start==fields['入院日期'] and end['when'][:10]==fields['出院日期']==stay['end'],'住院日期冲突')
        test(start<=events[stay['operation']]['when'][:10]<=stay['end'],'手术日期异常')
        test((date.fromisoformat(stay['end'])-date.fromisoformat(start)).days==stay['duration']==int(fields['住院天数']),'住院天数错误')
    route=p['truth']['route']
    if route in ('rfa','drug','crt','palliative','normal','benign','low','highrisk','lost','transfer'):
        test(not any(e['kind']=='手术' for e in events.values()),'治疗路径冲突')
    if route in ('normal','highrisk'):test(not biopsies,'阴性路径出现病理标本')
    outcome=p['truth']['outcomes'][-1]
    test((outcome['type']=='死亡')!=outcome['censored'],'删失标记冲突')
    if outcome['type']=='死亡':test(all(e['when']<=outcome['when'] for e in events.values()),'死亡后出现就诊')
    return errors

def features(p):
    cutoff=p['truth']['cutoff']
    return [e['id'] for e in p['events'] if e['available']<=cutoff]
