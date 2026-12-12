from check import *
from mathocr import analyze
from pypdf import PdfReader
from base64 import b64encode
from PIL import ImageDraw
import sys
def verify():
    print('checking web outputs')
    assert len(PdfReader(out/'web-merge.pdf').pages)==6
    assert len(Document(out/'web-word.docx')._element.xpath('//m:oMath'))==3
    assert len(Document(out/'web-tex.docx')._element.xpath('//m:oMath'))==1
    wb=load_workbook(out/'web-excel.xlsx')
    assert wb.worksheets[0]['B2'].value==1.23
    assert len(wb.worksheets[1]._images)==3
    assert 'short note' in PdfReader(out/'web-unlock.pdf').pages[0].extract_text()
    assert 'short note' not in PdfReader(out/'web-redact.pdf').pages[0].extract_text()
    assert PdfReader(out/'web-organize.pdf').pages[1].rotation==90
    print('web outputs OK')
    doc=pdf.open()
    p=doc.new_page()
    for i,kind in enumerate((pdf.PDF_WIDGET_TYPE_TEXT,pdf.PDF_WIDGET_TYPE_CHECKBOX)):
        w=pdf.Widget()
        w.field_type=kind
        w.field_name='field'+str(i)
        w.rect=pdf.Rect(40,40+i*80,200-i*140,70+i*80)
        p.add_widget(w)
    form=save(doc)
    fields=preview(form,{'forms':True})['fields']
    print(fields)
    filled=check('forms',{'fields':{str(f['id']):('Test' if f['kind']==7 else f['on']) for f in fields}},[form])
    print(PdfReader(io.BytesIO(filled)).get_fields())
    assert PdfReader(io.BytesIO(filled)).get_fields()['field0']['/V']=='Test'
    im=Image.new('RGBA',(500,800),(0,0,0,0))
    ImageDraw.Draw(im).line([(30,40),(70,70),(30,65)],fill='blue',width=5)
    b=io.BytesIO()
    im.save(b,'PNG')
    assert check('sign',{'marks':[{'page':0,'image':'data:image/png;base64,'+b64encode(b.getvalue()).decode()}]})
    assert check('scan',{'size':'a4'},[image])
    if '--office-pdf' in sys.argv:
        print('checking formula on vector PDF')
        with pdf.open(out/'docx.pdf') as doc:
            blocks,formulas=analyze(doc[0],{})
            print('vector equations',[f['code'] for f in formulas])
    print('Checking OCR on scanned paper')
    pic=render(read_pdf(raw)[0],180).tobytes('png')
    scan=read_pdf(images_pdf([pic],{'size':'a4'})[0])
    blocks,formulas=analyze(scan[0],{})
    print('scanned tables',[b[2] for b in blocks if b[1]=='table'])
    print('scanned equations',[f['code'] for f in formulas])
    print('OK')
if __name__=='__main__':verify()
