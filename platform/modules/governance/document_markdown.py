"""Markdown presentation of parser output, without clinical field rewriting."""
import json
import re


def literal(value):
    text=re.sub(r'([\\\x60*_{}\[\]<>|~])',r'\\\1',str(value))
    text=re.sub(r'(?m)^([ \t]*)([#+-])(?=[ \t])',r'\1\\\2',text)
    return re.sub(r'(?m)^([ \t]*\d+)([.)])(?=[ \t])',r'\1\\\2',text)


def fence(value,language='json'):
    text=value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,indent=2,default=str)
    length=max([3]+[len(v)+1 for v in re.findall(r'\x60+',text)])
    ticks='\x60'*length
    return ticks+language+'\n'+text+'\n'+ticks


def table(rows):
    if not rows:return ''
    width=max((len(r) for r in rows),default=0)
    if not width:return ''
    def cell(v):
        return literal('' if v is None else v).replace('\r\n','\n').replace('\n','<br>')
    header='| '+' | '.join('列 '+str(i+1) for i in range(width))+' |'
    rule='| '+' | '.join('---' for _ in range(width))+' |'
    body=['| '+' | '.join(cell(row[i]) if i<len(row) else '' for i in range(width))+' |' for row in rows]
    return '\n'.join([header,rule]+body)


def render(document,filename):
    content=document['content']
    kind=document['file_type']
    out=['# '+literal(filename),'## 解析内容']
    if kind=='txt':
        out.append(literal(content))
    elif kind=='pdf':
        for index,page in enumerate(content['pages'],1):
            out+=['### 第 '+str(index)+' 页',literal(page.get('text') or '')]
            if page.get('ocr'):
                out+=['#### OCR 文本',literal(page['ocr'].get('text',''))]
        if content.get('metadata'):out+=['### 文档属性',fence(content['metadata'])]
    elif kind=='xlsx':
        for name,rows in content.items():out+=['### '+literal(name),table(rows)]
    elif kind=='csv':
        out.append(table(content))
    elif kind=='docx':
        out.append('\n\n'.join(literal(v) for v in content['paragraphs']))
        for index,rows in enumerate(content['tables'],1):out+=['### 表格 '+str(index),table(rows)]
        if content.get('images'):out+=['### 图片引用',fence(content['images'])]
    elif kind in ('png','jpg','jpeg'):
        out+=['### OCR 文本',literal(content.get('ocr',{}).get('text',''))]
        out+=['### 图片属性',fence({k:v for k,v in content.items() if k!='ocr'})]
    else:
        out.append(fence(content))
    return '\n\n'.join(out)+'\n'
