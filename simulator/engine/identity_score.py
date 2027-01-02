"""Compare a platform snapshot to private identities without exporting the mapping."""
from collections import Counter, defaultdict
import json
from pathlib import Path


def score(root, results, through=5):
    from .verify import verify
    root = Path(root)
    if not 1 <= through <= 5 or not (root/'truth'/'answers.json').is_file():
        raise ValueError('评分需要原始运行目录及 1 至 5 的轮次')
    verify(root)
    truth = json.loads((root/'truth'/'answers.json').read_text('utf8'))
    cases = {r['path']:r for r in truth['files'] if r['round']<=through}
    if not isinstance(results, list):
        raise ValueError('需要逐文件结果数组')
    rows = {r['path']:r for r in results}
    if len(rows)!=len(results) or cases.keys()!=rows.keys():
        raise ValueError('结果路径缺失、重复或超出本轮范围')
    expected_groups, reported_groups = defaultdict(Counter), defaultdict(Counter)
    controls = Counter()
    available = Counter()
    for key, case in cases.items():
        result = rows[key]
        pid = result['patient_id']
        if not isinstance(pid, (str,int,type(None))) or isinstance(pid,bool):
            raise ValueError('患者编号格式无效')
        owner = (case['org'],case['owner'])
        linked = pid is not None and str(pid).strip()!=''
        action = case['expected']
        if action in ('去重','隔离'):
            controls[action+'应处理'] += 1
            if result.get('status') == action:
                controls[action+'命中'] += 1
            continue
        if action=='人工复核':
            controls['应复核'] += 1
            if result.get('status')=='人工复核':
                controls['复核命中'] += 1
        if action=='持续待关联' or (action=='待关联后回溯' and through<3):
            controls['应暂存'] += 1
            if linked:
                controls['过早关联'] += 1
            continue
        available[owner] += 1
        if linked:
            group = (case['org'],str(pid))
            reported_groups[group][owner] += 1
            expected_groups[owner][group] += 1
        if action=='待关联后回溯':
            controls['应回溯'] += 1
            report = next(r for r in cases.values() if r.get('related')==key)
            if linked and str(pid)==str(rows[report['path']]['patient_id']):
                controls['与补传报告同档'] += 1

    def pairs(n):
        return n*(n-1)//2

    expected = sum(pairs(n) for n in available.values())
    predicted = sum(pairs(sum(g.values())) for g in reported_groups.values())
    correct = sum(pairs(n) for g in reported_groups.values() for n in g.values())
    return dict(轮次=through, 交付文件=len(cases), 可评文件=sum(available.values()),
                已归档文件=sum(sum(g.values()) for g in reported_groups.values()),
                混入多人的档案数=sum(len(g)>1 for g in reported_groups.values()),
                一人多档人数=sum(len(g)>1 for g in expected_groups.values()),
                同人文件对精确率=correct/predicted if predicted else None,
                同人文件对召回率=correct/expected if expected else None, 场景计数=dict(controls))


if __name__=='__main__':
    from argparse import ArgumentParser
    parser = ArgumentParser()
    parser.add_argument('run',type=Path)
    parser.add_argument('results',type=Path)
    parser.add_argument('--through',type=int,default=5)
    args = parser.parse_args()
    print(json.dumps(score(args.run,json.loads(args.results.read_text('utf-8-sig')),args.through),
                     ensure_ascii=False,indent=2))
