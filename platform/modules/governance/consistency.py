"""Conservative consistency flags. No source values or human corrections are overwritten."""
import re
from datetime import date
from collections import defaultdict

def value(text,label):
    m=re.search(r'(?:^|\s)'+label+r'[ \t]*[:：][ \t]*([^\s]+)',text,re.M)
    return m[1] if m else ''

def admission_flags(text):
    start=value(text,'入院日期')
    end=value(text,'出院日期')
    los=value(text,'住院天数').removesuffix('天')
    if not start or not end:return []
    try:delta=(date.fromisoformat(end)-date.fromisoformat(start)).days
    except ValueError:return ['住院日期格式异常']
    if delta<0 or (delta==0 and los.isdecimal() and int(los)>1):
        return ['住院日期冲突']
    if los.isdecimal() and abs(int(los)-delta)>1:return ['住院天数待核']
    return []

def specimen_flags(records):
    """Inputs are (review id, organization, patient key, extracted text).
    Require conflicting sample types, not merely the same ID on a supplementary report.
    """
    samples=defaultdict(list)
    for key,org,patient,text in records:
        number=value(text,'标本号')
        kind=value(text,'标本类型')
        if not number or not kind or not re.search('[A-Za-z0-9]',number):continue
        samples[org,patient,number].append((key,kind))
    flags={}
    for group in samples.values():
        if any('活检' in v for _,v in group) and any('切除' in v for _,v in group):
            for key,_ in group:flags[key]='标本号重复，取材类型不同'
    return flags
