"""Three deliberately different visual templates. Text is generated once for every format."""
from datetime import date,datetime
from pathlib import Path
import os
from PIL import Image,ImageDraw,ImageFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from .facts import HOSPITALS

def lines(p,e):
    born=date.fromisoformat(p['born'])
    day=date.fromisoformat(e['when'][:10])
    age=day.year-born.year-int((day.month,day.day)<(born.month,born.day))
    rows=[('姓名',p['name']),('性别',p['sex']),('年龄',str(age)+'岁'),('院内编号',p['code']),
          ('就诊编号',e['visit']),('文书编号',e['id']),('发生时间',e['when'].replace('T',' ')),
          ('报告日期',e['signed'][:10]),('签发时刻',e['signed'][11:])]
    for k,v in e['fields'].items():rows.append((k,str(v)))
    for lab in e.get('labs',[]):
        rows.append((lab['标准字段'].split('::')[1],
                     f"{lab['结果']} {lab['单位']} {lab['异常标记']}    参考 {lab['参考下限']}–{lab['参考上限']}"))
    return rows

def plain(p,e):
    return HOSPITALS[p['org']]+' · 仿真资料\n'+e['kind']+'记录\n'+'\n'.join(k+'：'+v for k,v in lines(p,e))+'\n仅供软件测试\n'

def font():
    path=Path(os.getenv('SIM_FONT','C:/Windows/Fonts/simsun.ttc'))
    if not path.is_file():raise RuntimeError('Set SIM_FONT to a Chinese TrueType font.')
    return str(path)

def render(path,p,e):
    if path.suffix=='.txt':
        path.write_text(plain(p,e),encoding='utf8',newline='\n')
        return
    layout=list(HOSPITALS).index(p['org'])
    color=['#15695e','#285577','#804736'][layout]
    pdf=path.suffix=='.pdf'
    if pdf:
        if 'SIMCN' not in pdfmetrics.getRegisteredFontNames():pdfmetrics.registerFont(TTFont('SIMCN',font()))
        canvas=Canvas(str(path),pagesize=(600,840),invariant=True,pageCompression=1)
        canvas.setTitle('ECFL SIM '+e['id']);canvas.setAuthor('ECFL Simulator')
        def text(x,y,value,size,ink):
            canvas.setFont('SIMCN',size)
            canvas.setFillColor(ink)
            canvas.drawString(x,840-y-size,value)
        def rule(y,ink):
            canvas.setStrokeColor(ink);canvas.line(44,840-y,556,840-y)
    else:
        im=Image.new('RGB',(1200,1680),'white')
        draw=ImageDraw.Draw(im)
        fonts={}
        def text(x,y,value,size,ink):
            if size not in fonts:fonts[size]=ImageFont.truetype(font(),size*2)
            draw.text((2*x,2*y),value,font=fonts[size],fill=ink)
        def rule(y,ink):draw.line((88,2*y,1112,2*y),fill=ink,width=2)
    text(44,31,HOSPITALS[p['org']],16,color)
    text(384,34,'ECFL  /  仅供软件测试',12,color)
    title=e['kind']+'记录'
    text(44 if layout==1 else 300-len(title)*11,68,title,22,'#152827')
    rule(108,color)
    rows=lines(p,e)
    if layout==2:rows=rows[:3]+rows[5:9]+rows[3:5]+rows[9:]
    for i,(k,v) in enumerate(rows):
        y=123+i*29
        if i==9:rule(y-7,color)
        if layout==0:text(50,y,k+'：'+v,13,'#162626')
        elif layout==1:
            text(52,y,k+'：',13,'#415466');text(184,y,v,13,'#162626')
        else:
            text(58,y,k+'： '+v,13,'#162626')
            if i%2:rule(y+22,'#e5e4df')
    rule(773,color)
    text(44,789,'合成病例  ·  不代表真实诊疗信息',11,color)
    text(413,789,e['id'][-12:]+'  /  1',10,color)
    if pdf:canvas.showPage();canvas.save()
    else:im.save(path,compress_level=3)
