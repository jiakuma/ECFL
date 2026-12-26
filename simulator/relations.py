"""Independent source exports. The answer key stays outside input/."""
import argparse, json, random, hashlib
from pathlib import Path
from engine.media import scope, series, uid
from pydicom import dcmread
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from PIL import Image,ImageDraw,ImageFont

def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')

def generate(out,size,seed):
    out.mkdir(parents=True,exist_ok=False)
    rng=random.Random(seed)
    truth=dict(persons={},groups={},owners={},pairs={},batches={})
    centers=['H01','H02','H03']
    plan=[]
    if size:
        solo,dual,triple=(90,8,6) if size==300 else (8,1,3)
        plan=[[o] for o in centers for _ in range(solo)]+[pair for pair in (centers[:2],centers[1:],centers[::2]) for _ in range(dual)]+[centers]*triple
    else:
        plan=[['H01'] for _ in range(15)]
        plan[5].append('H02')
        plan.append(['H02'])
    for org in centers:
        root=out/'input'/org
        root.mkdir(parents=True)
        maps=[]; batches=[[] for _ in range(5)]
        def key():return f'{rng.getrandbits(48):012X}'
        def mapping(system,num,start='',end=''):
            maps.append(dict(master=master,name=name,sex='女',born='1965-04-01',system=system,issuer=org+'-IT',type='就诊卡',number=num,start=start,end=end))
        def add(system,kind,body='',file=None,b=0,number=None,**more):
            obj=key()
            if not file:
                file=root/(obj+'.txt')
                file.write_text(body+'\n来源单号 '+obj,encoding='utf8')
            src=dict(system=system,issuer=org+'-IT',type='就诊卡',number=number or codes[system],object=obj,
                version=1,kind=kind,file=file.name,when='2025-01-03 09:00',available='2025-01-05 10:00',signed='2025-01-04 11:00')
            src.update(more)
            batches[b].append(src)
            truth['owners'][obj]=[org,master]
            return src
        def update(r,b,**kw):
            x=dict(r,**kw);x['version']=r['version']+1
            batches[b].append(x)
            return x
        def change(r,b,body):
            f=root/(key()+'.txt');f.write_text(body,encoding='utf8')
            return update(r,b,file=f.name,available='2025-02-02 09:00',signed='2025-02-01 10:00')
        def image(**kw):
            f=root/(key()+'.png');scope(f,{},dict(id=f.stem))
            return add('ENDO','内镜关键帧',file=f,**kw)
        for i,hospitals in enumerate(plan):
            if org not in hospitals:continue
            g=0 if size else [1,2,2,3,3,4,4,5,6,7,8,9,10,11,12,4][i]
            master='R'+key() if size or i not in (6,15) else 'R000777'
            name='仿真同名' if g==2 else '仿真'+master[-4:]
            truth['persons'].setdefault(i,{})[org]=master
            truth['groups'].setdefault(f'G{g:02}',[]).append([org,master])
            systems={1:'HIS LIS PACS',5:'EMR',6:'PACS',7:'ENDO',8:'ENDO PATH',9:'ENDO PATH',10:'ENDO',11:'PACS',12:'PATH',0:'HIS LIS ENDO PATH'}.get(g,'HIS')
            codes={k:key() for k in systems.split()}
            for system,num in codes.items():mapping(system,num)
            if g in (0,1,2,3,4):
                add('HIS','治疗记录' if org=='H02' else '问卷','仿真诊疗记录')
                if g in (0,1):
                    add('LIS','检验','白蛋白 42 g/L',lab=['白蛋白','42','g/L','35–50'])
                if g==1:add('PACS','CT','胸部检查')
                if g==3:
                    mapping('HIS','OLD001',*(['','2024-01-01'] if i==3 else ['2024-01-01','']))
                    add('HIS','病历','旧号资料',number='OLD001',when='2023-01-03 09:00' if i==3 else '2025-01-03 09:00')
                    if i==3:
                        x=add('HIS','病历','日期不明',number='OLD001',when='')
                        truth['owners'][x['object']]=[org,None]
            if g==5:
                body='未见转移。疑似早癌。家族史有食管鳞癌。'
                f=root/(key()+'.pdf');pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
                pdf=Canvas(str(f),invariant=1);pdf.setFont('STSong-Light',18);pdf.drawString(42,700,body);pdf.save()
                doc=key()
                r=add('EMR','病历',file=f,report=doc)
                f=root/(key()+'.png');im=Image.new('RGB',(1080,240),'white')
                ImageDraw.Draw(im).text((40,60),body,'black',font=ImageFont.truetype('simsun.ttc',36))
                im.save(f);add('EMR','病历',file=f,report=doc,transcript=body)
                change(r,2,'更正：未见转移。家族史有食管鳞癌。')
            if g in (6,11):
                for _ in range(2 if g==6 else 1):
                    acc=key();study=uid(acc)
                    report=add('PACS','CT','胸部平扫',accession=acc)
                    for n in range(2 if g==6 else 1):
                        files=list(series(root,dict(code=codes['PACS'],sex='女',born='1965-04-01'),dict(id=key(),when='2025-01-03 09:00'),3))
                        rng.shuffle(files)
                        for j,(f,m) in enumerate(files):
                            ds=dcmread(f);ds.StudyInstanceUID=study;ds.SeriesNumber=n+1;ds.AccessionNumber=acc;ds.FrameOfReferenceUID=uid(acc+'ref')
                            if g==11 and j==2:ds.PatientID='UNKNOWN'
                            ds.save_as(f)
                            r=add('PACS','CT 切片',file=f,accession=acc)
                            if g==6:truth['pairs'][r['object']]=report['object']
                            elif j==0:
                                batches[0].append(r.copy())
                                other=root/(key()+'.dcm');ds.SOPInstanceUID=uid(key());ds.PixelData=bytes(len(ds.PixelData));ds.save_as(other)
                                add('PACS','CT 切片',file=other,accession=acc)
                if g==11:
                    f=root/(key()+'.dcm');f.write_bytes(b'broken')
                    add('PACS','CT 切片',file=f,accession=acc)
            if g==7:
                acc=key();add('ENDO','内镜','食管检查',accession=acc)
                update(image(),1,accession=acc)
            if g in (0,8,9,10):
                acc=key();lesions={'A':'食管 25 cm','B':'食管 32 cm'}
                report=add('ENDO','内镜','食管检查 A 25 cm B 32 cm',accession=acc,lesions=lesions)
                for j in range(6 if g==8 else 1):
                    l='B' if j>=3 else 'A'
                    kw=dict(accession=acc,frame=f'F{j+1:02}',target=l)
                    if size:
                        # Lightweight series for scale testing.
                        f=root/(key()+'.png');Image.new('RGB',(128,128),'#804947').save(f,pnginfo=png_id(f.stem))
                        r=add('ENDO','内镜关键帧',file=f,**kw)
                    else:r=image(**kw)
                    truth['pairs'][r['object']]=report['object']
                    if g==8 and j==4:update(r,2,target='')
                if g==10:
                    add('ENDO','内镜','切除后复查',accession=key(),lesions={'C':'食管 25 cm'},prior=acc,when='2025-01-04 09:00')
                    continue
                for j,targets in enumerate([['A'],['B']] if g==8 else [['A'],['A'],['A','B']] if g==9 else [['A']]):
                    label='高级别上皮内瘤变' if (g==8 and not j) or g==9 else '鳞癌'
                    tube=f'S{j+1:02}'
                    r=add('PATH','病理',tube+' '+label,parent=acc,sample=tube,targets=targets,collection=key(),slide=key(),label=label)
                    if g==8 and j:update(r,3,withdraw=True)
                    if g==9 and not j:add('PATH','补充报告','补充免疫组化',parent=acc,sample=tube,targets=targets,b=1)
            if g==12:
                r=add('PATH','病理','初步结果',available='2025-01-17 09:00',signed='2025-01-13 09:00')
                update(change(r,2,'更正结果'),3,withdraw=True)
        save(root/'index.json',maps)
        batches[4]=sum(batches[:4],[])
        for b,rows in enumerate(batches):
            for row in rows:row['digest']=hashlib.sha256((root/row['file']).read_bytes()).hexdigest()
            save(root/f'{b+1}.json',rows)
            truth['batches'][org+str(b+1)]=len(rows)
    truth.update(seed=seed,size=size,expected_scc=[3,3,2,0,0] if not size else None)
    save(out/'truth'/'answers.json',truth)

def png_id(value):
    from PIL.PngImagePlugin import PngInfo
    m=PngInfo();m.add_text('source',value);return m

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path);p.add_argument('--size',type=int,choices=[0,30,300],default=0)
    p.add_argument('--seed',type=int,default=261235)
    generate(**vars(p.parse_args()))
