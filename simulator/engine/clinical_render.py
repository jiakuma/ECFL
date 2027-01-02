"""Print and laboratory interface exports from the same case."""
from io import BytesIO
from functools import lru_cache
from pathlib import Path
from reportlab.graphics.barcode.code128 import Code128
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from .render import font,lines
from .facts import rng

NOTICE='合成数据 · 仅供系统演示'
W,H=A4
def stamp(t):return t.replace('T',' ')
def extension(p,e,i):
    if e.get('panel')=='CBC' and e['stage']=='早筛' and i%4==2:return '.png'
    if e['kind']=='内镜' and i%5==4:return '.png'
    if e['kind'] in ('随访','治疗记录','问卷') and i%3==1:return '.txt'
    if e.get('panel') in ('BIO','COAG') and (i+int(e['id'].split('-E')[1][:3]))%4==1:return '.txt'
    return '.pdf'

def plain(p,e):
    attrs=lines(p,e)[:4]
    if 'birth_label' in p:attrs[2]=('出生日期',p['birth_label'])
    out=[p['hospital']+'  '+e['title']+'  '+NOTICE,
         '  '.join(k+'：'+str(v) for k,v in attrs),'就诊编号：'+e['visit']+'  文书编号：'+e['id'],
         '科室：'+e['requester']+'  床号：'+e['bed']+'  流水号：'+e['accession']]
    if 'panel' in e:
        out+=['标本类型：'+e['material']+'  检验方法：'+e['method'],
              '申请时间：'+stamp(e['ordered'])+'  采样时间：'+stamp(e['when'])+'  接收时间：'+stamp(e['received']),
              '序号\t简称\t项目名称\t结果\t提示\t单位\t参考区间\t上次结果\t上次日期\t方法']
        for i,x in enumerate(e['labs'],1):
            out.append(str(i)+'\t'+'\t'.join(x[k] or '—' for k in ('英文简称','打印名称','原始结果','异常标记','原始单位','原始范围','上次结果','上次日期','方法')))
    else:
        out+=['记录时间：'+stamp(e['when'])]+['【'+a+'】'+b for a,b in e['sections']]
    out+=['报告时间：'+stamp(e['signed'])+'  记录医师：'+e['author']+'  审核医师：'+e['audit']]
    return '\n'.join(out)+'\n'

@lru_cache(None)
def fonts():
    for key,path in [('Song',font()),('Head','C:/Windows/Fonts/msyhbd.ttc'),('Sans','C:/Windows/Fonts/arial.ttf')]:
        fm.registerFont(TTFont(key,path if Path(path).exists() else font()))

def wrap(s,size,width):
    import re
    part=''
    for ch in re.findall(r'黏膜下层|黏膜肌层|固有肌层|[A-Za-z0-9]+(?:[./][A-Za-z0-9]+)*|.',s):
        if fm.stringWidth(part+ch,'Song',size)>width and ch not in '。，、；）':
            cut=max(part.rfind(mark) for mark in '，；。')
            if cut>=len(part)*.66:
                yield part[:cut+1]
                part=part[cut+1:]
            else:
                yield part
                part=''
        part+=ch
    if part:yield part

def pdf(p,e):
    fonts()
    out=BytesIO()
    c=Canvas(out,pagesize=A4,invariant=1)
    c.setTitle(e['title']+' | '+NOTICE)
    org=p['org']
    accent={'H01':'#164d62','H02':'#222222','H03':'#2b5344'}[org]
    ink='#151e23';gray='#46535a';pale={'H01':'#e7eff3','H02':'#eeeeee','H03':'#e7efea'}[org]
    def label(x,y,s,size=10,face='Song',color=ink,align='left',maxw=None):
        s=str(s)
        if face=='Sans' and not s.isascii():face='Song'
        if maxw:size=min(size,size*maxw/max(1,fm.stringWidth(s,face,size)))
        c.setFillColor(HexColor(color));c.setFont(face,size)
        {'left':c.drawString,'center':c.drawCentredString,'right':c.drawRightString}[align](x,H-y,s)
    def rule(y,color=accent,w=.7):
        c.setLineWidth(w);c.setStrokeColor(HexColor(color));c.line(36,H-y,W-36,H-y)
    def box(x,y,w,h,color):
        c.setFillColor(HexColor(color));c.rect(x,H-y-h,w,h,fill=1,stroke=0)
    lab='panel' in e
    pages=[[]]
    if not lab:
        y=177
        for k,v in e['sections']:
            body=[line for para in v.splitlines() for line in wrap(para,11.5,492)]
            if y+21+len(body)*19>747:
                pages.append([]);y=177
            pages[-1].append((y,k,body));y+=36+19*len(body)
    appendix=[a for a in p['events'] if a.get('panel') and a['visit']==e['visit'] and a['available']<=e['when']] if e['kind']=='出院' else []
    total=len(pages)+bool(appendix)
    for page in range(total):
        extra=page==len(pages)
        label(36,36,p['hospital'],15,'Head',accent)
        label(36,52,e['dept']+'  /  '+('住院' if '-I' in e['visit'] else '门诊'),9,'Song',gray)
        barcode=Code128(e['accession'],barWidth=.79,barHeight=19,quiet=False)
        barcode.drawOn(c,W-36-barcode.width,H-42)
        label(W-36,53,e['accession'],9,'Sans',ink,'right')
        label(W/2,80,'出院小结附页 · 住院检验摘录' if extra else e['title'],18,'Head',accent,'center')
        rule(92,w=1.5)
        for x,(k,v) in zip([38,139,219,307,460],lines(p,e)[:3]+[('科室',e['requester']),('床号',e['bed'])]):
            label(x,111,k+'：'+v,10.5)
        label(38,130,'院内编号：'+p['code'])
        if 'birth_label' in p:label(440,130,'出生日期：'+p['birth_label'],9,maxw=118)
        label(260,130,'就诊编号：'+e['visit'])
        rule(141)
        if lab:
            label(38,159,'标本类型：'+e['material'])
            label(260,159,'检测方法：'+e['method'])
            for x,k,v in zip([38,215,392],['申请','采样','接收'],['ordered','when','received']):
                label(x,177,k+'时间：'+stamp(e[v]),9.5)
            cols=[('序号',28,''),('检验项目',108,'打印名称'),('简称',64,'英文简称'),('结果',53,'原始结果'),('提示',31,'异常标记'),('单位',62,'原始单位'),('参考区间',70,'原始范围'),('上次结果',49,'上次结果'),('上次日期',58,'上次日期')]
            if org=='H02':cols[1],cols[2]=cols[2],cols[1]
            if org=='H03':cols[5],cols[6]=cols[6],cols[5]
            box(36,188,523,22,pale);rule(188);rule(210)
            step=21 if len(e['labs'])>15 else 28
            for i,row in enumerate([{}]+e['labs']):
                x=36
                if i:rule(210+i*step,'#c4cdd0',.35)
                for name,width,key in cols:
                    value=name if not i else str(i) if not key else row[key] or '—'
                    flag=row.get('异常标记')
                    marked=flag and key in ('原始结果','异常标记')
                    color=('#94321e' if flag!='↓' else '#134d8a') if marked and org!='H02' else ink
                    left=key=='打印名称'
                    label(x+4 if left else x+width/2,203 if not i else 210+i*step-step/2+3.5,value,
                          9 if not i or key in ('上次日期','英文简称') else 10,
                          'Head' if not i or marked else 'Sans',color,'left' if left else 'center',width-5)
                    x+=width
            y=210+len(e['labs'])*step
            rule(y)
            note='标本溶血，血钾未予报告，请重新送检。' if any(l['异常标记']=='复查' for l in e['labs']) else '↑ 高于参考上限，↓ 低于参考下限。历史结果列仅列本院前次有效记录。'
            label(38,y+19,'备注：'+note,9.5)
            methods='   '.join(x['英文简称']+' '+x['方法'] for x in e['labs'] if x['方法'])
            if methods and e['panel']=='BIO':
                for j,t in enumerate(wrap(methods,9.5,510)):label(38,y+41+16*j,t,9.5,'Song',gray)
            label(38,738,'本报告仅对本次送检标本负责。不同方法学及单位下的检测结果请勿直接比较。',9,'Song',gray)
        elif extra:
            y=180
            for a in appendix:
                label(38,y,a['title']+'    '+stamp(a['when']),11,'Head',accent)
                y+=24
                for l in a['labs']:
                    if l['英文简称'] not in ('WBC','HGB','PLT','NEUT#','ALB','ALT','CREA','K','PT','INR','D-D','FIB'):continue
                    for x,v in zip([45,200,270,335,421],[l['打印名称'],l['英文简称'],l['原始结果']+' '+l['异常标记'],l['原始单位'],l['原始范围']]):
                        label(x,y,v,10.5)
                    rule(y+7,'#c4cdd0',.35);y+=26
                y+=19
            label(38,y,'以上为住院期间部分检验结果，参考区间及标本备注详见各次原始检验单。',10)
        else:
            label(38,156,{'病理':'取材时间','内镜':'检查时间','CT':'检查时间','手术':'开始时间'}.get(e['kind'],'记录时间')+'：'+stamp(e['when']),9,'Song',gray)
            label(260,156,('申请医师：' if e['kind'] in ('内镜','病理','CT','补充报告') else '接诊医师：')+p['context']['doctor'],9,'Song',gray)
            for y,k,body in pages[page]:
                emph=k.endswith(('意见','诊断','结论'))
                if emph:box(36,y-7,523,28+19*len(body),pale)
                if org!='H02':box(37,y-4,2.5,12,accent)
                label(46,y+6,('【'+k+'】' if org=='H02' else k),11.5,'Head',accent)
                for j,t in enumerate(body):label(57,y+27+19*j,t,11.5)
        rule(750,w=1.1)
        label(38,771,('检验者' if lab else '报告医师')+'：'+e['author'])
        label(200,771,('审核者' if lab else '审核医师')+'：'+e['audit'])
        label(355,771,'报告时间：'+stamp(e['signed']))
        rule(785,'#abbabe',.5)
        label(38,803,e['id'],9,'Sans',gray)
        label(W/2,803,NOTICE,9,'Head',gray,'center')
        label(558,803,f'第 {page+1} 页 / 共 {total} 页',9,'Song',gray,'right')
        c.showPage()
    c.save()
    return out.getvalue()

def render(path,p,e):
    if path.suffix=='.txt':
        path.write_text(plain(p,e),encoding='utf8')
        return
    data=pdf(p,e)
    if path.suffix=='.pdf':
        path.write_bytes(data)
        return
    import pypdfium2 as pdfium
    import numpy as np
    from PIL import Image,ImageFilter
    r=rng(e['id'],'scan')
    with pdfium.PdfDocument(data) as doc:
        if len(doc)!=1:raise ValueError('scan requires one page')
        im=doc[0].render(scale=2.25).to_pil().convert('L')
    im=im.rotate(r.uniform(-.65,.65),Image.Resampling.BICUBIC,fillcolor=255).filter(ImageFilter.GaussianBlur(.48))
    noise=np.random.default_rng(r.randrange(2**32)).normal(-4,2.2,(im.height,im.width))
    Image.fromarray(np.clip(np.asarray(im)+noise,0,255).astype('uint8')).save(path,dpi=(162,162))
