import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from modules.governance import relation_search as search,relation_structure as structure

def source(mid,kind,text='',**meta):
    content=dict(file_type='txt',content=text)
    if kind=='内镜关键帧':content=dict(file_type='png',content=dict(width=128,height=128,ocr=dict(text='')))
    if kind=='CT 切片':
        content=dict(file_type='dcm',content={'00080050':{'Value':['CT001']},
            '0020000D':{'Value':['1.2.3']},'0020000E':{'Value':['1.2.3.1']}})
    return search.inspect(dict(id=mid,kind=kind,filename=str(mid),
        evidence=json.dumps(dict(dict(system='ENDO',issuer='H01',when='2026-01-01'),**meta)),document=json.dumps(content)))

def build(files):
    events,members,assigned=structure.build(files,'H01')
    for f in files:f['examination']=assigned.get(f['mid'])
    edges,_=search.analyze(files,False)
    return events,members,structure.normalize(edges,assigned)

def check():
    files=[source(1,'内镜','检查号：E001\n病灶 A：距门齿30cm 活检\n图像定位：A 对应 F01–F02',accession='E001'),
        source(2,'内镜关键帧',accession='E001',frame='F01',target='A'),
        source(3,'内镜关键帧',accession='E001',frame='F02',target='A'),
        source(4,'取材记录','检查号：E001\n申请号：P001\n取材号 T001 S001 A 活检 3 块'),
        source(5,'病理申请单','取材检查号：E001\n申请号：P001\n取材号 T001 S001 A 活检 3 块',system='PATH'),
        source(6,'病理','申请号：P001\n标本号：S001\n病理诊断：鳞癌',system='PATH'),
        source(7,'CT','检查号：CT001',system='PACS',accession='CT001'),
        source(8,'CT 切片',system='PACS',accession='CT001'),
        source(9,'CT 切片',system='PACS',accession='CT001')]
    events,members,edges=build(files)
    assert len(events)==2 and len(members)==9
    assert all(m['decision']=='确认' for m in members)
    assert not any(a['kind']==b['kind']=='文件' for a,b,*_ in edges)
    assert len([r for r in edges if r[2]=='病灶图片'])==2
    assert len([r for r in edges if r[2]=='病灶标本'])==1
    specimens={id(o['canonical']) for f in files for o in f['objects'] if o['kind']=='标本'}
    assert len(specimens)==1
    specimen=next(o['canonical'] for f in files for o in f['objects'] if o['kind']=='标本')
    assert {r['material'] for r in specimen['sources']}=={4,5,6}
    assert len([m for m in members if m['series']])==2
    ambiguous=[source(10,'内镜','检查号：E002',accession='E002'),
        source(11,'内镜','检查号：E002',accession='E002',when='2026-02-01'),
        source(12,'内镜关键帧',accession='E002',when='')]
    es,ms,_=build(ambiguous)
    assert len(es)==2
    assert len([m for m in ms if m['material']==12 and m['decision']=='待核对'])==2
    mixed=[source(20,'内镜','检查号：E003\n病灶 A：食管中段\n病灶 B：食管下段',accession='E003'),
        source(21,'取材记录','检查号：E003\n申请号：P003\n取材号 T003 S003 A、B 活检 3 块')]
    _,_,relations=build(mixed)
    assert len(relations)==2 and all(r[2]=='病灶标本' and r[-1] and r[3]['mixed'] for r in relations)
    repeated=[source(30,'内镜','检查号：E004',accession='E004'),
        source(31,'病理','取材检查号：E004\n申请号：P004\n标本号：S004\n取材号 T004 S004 A 活检 3 块\n病理诊断：鳞癌')]
    _,_,relations=build(repeated)
    assert len(relations)==1 and relations[0][2]=='标本结果' and relations[0][-1]
    conflicted=repeated+[source(32,'病理','取材检查号：E004\n申请号：P004\n标本号：S004\n病理诊断：未见癌')]
    _,_,relations=build(conflicted)
    assert len(relations)==2 and all(not r[-1] and r[4] for r in relations)
    print('PASS shared examinations, CT series, source merging, reused identifiers and mixed collection')

if __name__=='__main__':check()
