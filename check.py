from engine import *
from pathlib import Path
import sys
from docx import Document
from openpyxl import load_workbook
from pptx import Presentation

out=Path(__file__).resolve().parent/'.test-output'/'fish'
if not all((out/name).is_file() for name in ('paper.pdf','scan.png')):
    raise SystemExit('Run python tests/sample.py first.')
raw=(out/'paper.pdf').read_bytes()
image=(out/'scan.png').read_bytes()
def check(tool,args={},inputs=None):
    b,ext=convert(tool,inputs or [raw],args)
    if ext=='pdf':
        with read_pdf(b,args.get('key')) as doc:
            print(tool,len(doc),len(b),repr(doc[0].get_text()[-60:]))
    elif ext=='docx':
        wd=Document(io.BytesIO(b))
        print(tool,'math',len(wd._element.xpath('//m:oMath')),'tables',len(wd.tables))
    elif ext=='xlsx':
        wb=load_workbook(io.BytesIO(b))
        print(tool,wb.sheetnames,wb.worksheets[0]['B2'].value,wb['公式 LaTeX']['C2'].value)
    else:print(tool,ext,len(b))
    (out/(tool+'.'+ext)).write_bytes(b)
    return b
if __name__=='__main__':
    for t in sys.argv[1:]:
        if t=='merge' or t=='compare':check(t,{},[raw,raw])
        elif t in ('xlsx','docx','pptx'):check(t,{},[(out/({'xlsx':'excel','docx':'word','pptx':'ppt'}[t]+'.'+t)).read_bytes()])
        elif t in ('extract','delete'):check(t,{'pages':'1,3'})
        elif t=='organize':check(t,{'order':[{'n':1,'angle':90},{'n':0}]})
        elif t=='protect':check(t,{'key':'fish'})
        elif t=='unlock':check(t,{'password':'fish'},[check('protect',{'key':'fish'})])
        elif t=='watermark':check(t,{'text':'学术研究专用'})
        elif t=='ocr':check(t,{},[check('images',{},[image])])
        elif t=='tex':check(t,{},[r'\frac{a}{b} = \sqrt{x}'.encode()])
        elif t=='html':check(t,{},[b'<h1>Hello</h1><p>World</p>'])
        elif t=='layout':check('word',{'layout':'original','pages':'2'})
        elif t=='redact':check(t,{'marks':[{'page':0,'rect':[0,0,1,.15]}]})
        else:check(t)
