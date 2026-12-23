"""Parse numbered lab tables from text layers without relying on an Excel export."""
import re
from decimal import Decimal

def align_cells(cells):
    """Keep ambiguous cells out. Infer neither missing measurements nor units."""
    import unicodedata
    cells=[(x,y,h,unicodedata.normalize('NFKC',s).replace(' ','')) for x,y,h,s in cells]
    def header(title):
        matches=[c for c in cells if c[3]==title]
        return matches[0] if len(matches)==1 else None
    result=header('结果')
    unit=header('单位')
    if not result or not unit or abs(result[1]-unit[1])>result[2]:return []
    height=result[2]
    rows=[]
    for x,y,h,s in cells:
        if y<result[1]+height or abs(x-result[0])>1.35*height or not re.fullmatch(r'[<>]?\d+(\.\d+)?',s):continue
        adjacent=[c for c in cells if abs(c[1]-y)<.65*height]
        codes=[v for a,b,_,v in adjacent if a<result[0]-2*height and re.fullmatch(r'[A-Z][A-Z0-9%#-]{1,10}',v)]
        units=[v for a,b,_,v in adjacent if abs(a-unit[0])<1.55*height]
        if len(codes)==len(units)==1:
            rows.append('\t'.join(('OCR 行定位',codes[0],s,units[0])))
    return rows if len(rows)>=2 else []

def parse_table(lines,dictionary):
    layout=None
    for number,line in enumerate(lines,1):
        if line.startswith('OCR 行定位\t') and line.count('\t')==3:
            _,code,raw,unit=line.split('\t')
            if code not in dictionary or not re.fullmatch(r'\d{1,12}(\.\d{1,8})?',raw):continue
            spec=dictionary[code]
            if code=='HGB' and unit=='g/dL' and spec['unit']=='g/L':
                val=format((Decimal(raw)*10).normalize(),'f')
            elif unit.replace('×10^','10^').replace('μ','µ')==spec['unit']:val=raw
            else:continue
            yield {'row':number,'英文简称':code,'标准字段':spec['name'],'结果':val,'单位':spec['unit'],
                   '原始结果':raw,'原始单位':unit}
            continue
        if all(key in line for key in ('简称','结果','参考区间','单位','提示')):
            layout=(line.index('简称')<line.index('项目'),line.index('单位')<line.index('参考区间')) if '项目' in line else None
            continue
        if not layout or not re.match(r'^\d{1,3}\s',line):continue
        cols=line.replace('mg/L FEU','mg/L_FEU').split()
        if len(cols)<7:continue
        code=cols[1 if layout[0] else 2]
        if code not in dictionary:continue
        raw,flag=cols[3:5]
        if not re.fullmatch(r'[<>≤≥]?\d{1,12}(?:\.\d{1,8})?|标本溶血',raw):continue
        unit,interval=cols[5:7] if layout[1] else cols[6:4:-1]
        unit=unit.replace('_',' ').replace('—','')
        spec=dictionary[code]
        val=raw
        bounds=re.fullmatch(r'(?:(\d+(?:\.\d+)?)[–~-]|≤)(\d+(?:\.\d+)?)',interval)
        if not bounds:continue
        lo,hi=bounds.groups()
        if code=='HGB' and unit=='g/dL' and spec['unit']=='g/L':
            def convert(s):return format((Decimal(s)*10).normalize(),'f') if s else ''
            val=convert(raw) if raw[0].isdigit() else None
            if not val:continue
            lo,hi=convert(lo),convert(hi)
        elif unit.replace('×10^','10^').replace('μ','µ')!=spec['unit']:continue
        yield {'row':number,'英文简称':code,'标准字段':spec['name'],'结果':val,'单位':spec['unit'],
               '原始结果':raw,'原始单位':unit,'原始范围':interval,'参考下限':lo or '','参考上限':hi,
               '异常标记':flag if flag in ('↑','↓','复查') else ''}
