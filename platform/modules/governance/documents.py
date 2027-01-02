"""Immutable parser output. Derived review fields and classifications live elsewhere."""
from io import BytesIO, StringIO
from pathlib import Path
from importlib.metadata import version
import csv
import json


def migrate(c):
    c.execute("""CREATE TABLE source_documents(
        material INTEGER NOT NULL, revision INTEGER NOT NULL, digest TEXT NOT NULL,
        document TEXT NOT NULL CHECK(json_valid(document)), created TEXT DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(material,revision))""")
    c.execute("ALTER TABLE reviews ADD COLUMN document_revision INTEGER")


def parse(raw):
    ext = Path(raw['filename']).suffix.lower()
    data = raw['original']
    stream = BytesIO(data)
    def output(tool, content):
        import platform
        ver = platform.python_version() if tool=='Python' else version(tool)
        return dict(parser=tool, parser_version=ver, file_id=raw['file_no'],
                    file_type=ext[1:], digest=raw['digest'], content=content)

    if ext in ('.txt','.csv','.json'):
        text=data.decode('utf-8-sig')
        if ext=='.csv':
            return output('Python',list(csv.reader(StringIO(text,newline=''))))
        if ext=='.json':
            return output('Python',json.loads(text))
        return output('Python',text)
    if ext=='.xlsx':
        from openpyxl import load_workbook
        book=load_workbook(stream,read_only=True,data_only=False)
        sheets={}
        try:
            for sheet in book:
                rows=sheets[sheet.title]=[]
                for row in sheet.values:
                    if len(rows)>=5000:raise ValueError('sheet exceeds limit')
                    rows.append(list(row))
        finally:
            book.close()
        return output('openpyxl',sheets)
    if ext=='.docx':
        from docx import Document
        doc=Document(stream)
        return output('python-docx',dict(paragraphs=[p.text for p in doc.paragraphs],
            tables=[[[cell.text for cell in row.cells] for row in t.rows] for t in doc.tables],
            images=[r.target_ref for r in doc.part.rels.values() if r.reltype.endswith('/image')]))
    if ext=='.dcm':
        from pydicom import dcmread
        ds=dcmread(stream)
        for key in ('PixelData','FloatPixelData','DoubleFloatPixelData'):
            if key in ds:del ds[key]
        return output('pydicom',ds.to_json_dict(bulk_data_threshold=4096,
            bulk_data_element_handler=lambda e:'original:'+str(e.tag)))
    if ext in ('.png','.jpg','.jpeg'):
        from PIL import Image
        from .ocr import capture
        with Image.open(stream) as im:
            result=dict(format=im.format,size=im.size,mode=im.mode,
                        exif={str(k):v for k,v in im.getexif().items()})
        result['ocr']=capture(data)
        return output('Pillow',result)
    if ext=='.pdf':
        from pypdf import PdfReader
        import pypdfium2 as pdfium
        from .ocr import capture
        reader=PdfReader(stream)
        pages=[]
        for number,page in enumerate(reader.pages):
            item={'text':page.extract_text()}
            if not (item['text'] or '').strip():
                with pdfium.PdfDocument(data) as pdf:
                    buf=BytesIO()
                    pdf[number].render(scale=2).to_pil().save(buf,format='PNG')
                    item['ocr']=capture(buf.getvalue())
            pages.append(item)
        return output('pypdf',dict(pages=pages,metadata=dict(reader.metadata or {})))
    raise ValueError('unsupported')


def projection(doc):
    """Text adapter for legacy field extraction, never written back into content."""
    content=doc['content']
    ext=doc['file_type']
    from .ocr import layout
    def line(row):
        return '  '.join('' if v is None else str(v) for v in row)
    if ext=='pdf':
        return '\n'.join(f"第 {i} 页\n"+(v.get('text') or '')+layout(v.get('ocr',{}))
                         for i,v in enumerate(content['pages'],1)), 'PDF 文本 / OCR'
    if ext=='xlsx':
        return '\n'.join(k+' '+str(i)+'  '+line(row) for k,rows in content.items()
                         for i,row in enumerate(rows,1)), 'Excel'
    if ext=='docx':
        return '\n'.join(content['paragraphs']+[line(row) for t in content['tables'] for row in t]),'Word'
    if ext=='dcm':return '', '影像索引'
    if ext=='txt':return content,'文本'
    if ext=='csv':return '\n'.join(map(line,content)),'CSV'
    if ext=='json':return json.dumps(content,ensure_ascii=False),'JSON'
    return layout(content['ocr']),'Windows OCR'


def fetch(core,raw):
    with core.connect() as c:
        saved=c.execute("""SELECT revision,document FROM source_documents
            WHERE material=? AND digest=? ORDER BY revision DESC LIMIT 1""",
            (raw['id'],raw['digest'])).fetchone()
    if saved:
        return saved[0],json.loads(saved[1])
    doc=parse(raw)
    with core.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        saved=c.execute('SELECT revision,document FROM source_documents WHERE material=? AND digest=? ORDER BY revision DESC LIMIT 1',
                        (raw['id'],raw['digest'])).fetchone()
        if saved:return saved[0],json.loads(saved[1])
        revision=c.execute('SELECT coalesce(max(revision),0)+1 FROM source_documents WHERE material=?',
                           (raw['id'],)).fetchone()[0]
        doc['parse_version']=revision
        c.execute('INSERT INTO source_documents(material,revision,digest,document) VALUES(?,?,?,?)',
            (raw['id'],revision,raw['digest'],json.dumps(doc,ensure_ascii=False,default=str,allow_nan=False)))
    return revision,doc
