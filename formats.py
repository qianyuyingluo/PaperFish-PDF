import io
import re
import zipfile
import tempfile
import subprocess
from pathlib import Path

import pymupdf as pdf
from engine import need, InputError, render, save, subset, pack

ROOT=Path(__file__).parent
NO_WINDOW=getattr(subprocess,'CREATE_NO_WINDOW',0)


def pandoc(source,fmt='latex'):
    import pypandoc
    executable=Path(pypandoc.__file__).parent/'files'/'pandoc.exe'
    with tempfile.TemporaryDirectory() as tmp:
        p=subprocess.run([str(executable),'--sandbox','-f',fmt,'-t','docx','-o','out.docx'],
                         input=source.encode(),capture_output=True,timeout=100,cwd=tmp,creationflags=NO_WINDOW)
        need(p.returncode==0,'LaTeX 解析失败，请检查括号、环境和文件编码。')
        return (Path(tmp)/'out.docx').read_bytes()


def import_doc(tool,raw,o):
    if tool=='tex':
        text=raw.decode('utf-8-sig')
        if not re.search(r'\\(begin|section|documentclass)|\$|\\\[|\\\(',text):
            text='\\['+text.strip()+'\\]'
        return pandoc(text),'docx'
    if tool=='html':
        from browser_pdf import html_to_pdf
        return html_to_pdf(raw,o),'pdf'
    from lxml import etree
    need(zipfile.is_zipfile(io.BytesIO(raw)),'仅支持新版 Office 文件，请先另存为 DOCX、XLSX 或 PPTX。')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for name in z.namelist():
            need(not any(s in name.lower() for s in ['vbaproject','activex/','externallinks/','connections.xml','embeddings/']),'请先去除宏、外部数据或嵌入对象。')
            if name.endswith('.rels'):
                rels=etree.fromstring(z.read(name),parser=etree.XMLParser(resolve_entities=False,no_network=True))
                need(all(el.get('TargetMode')!='External' or el.get('Type','').endswith('/hyperlink') for el in rels),'请先移除外部链接资源。')
    with tempfile.TemporaryDirectory() as t:
        path=Path(t)
        (path/('input.'+tool)).write_bytes(raw)
        import sys
        try:
            r=subprocess.run([sys.executable,str(ROOT/'office.py'),tool],cwd=t,timeout=120,capture_output=True,creationflags=NO_WINDOW)
        except subprocess.TimeoutExpired:
            raise InputError('Office 导出超时，请检查 Office 是否有待确认的弹窗。')
        need(r.returncode==0 and (path/'output.pdf').exists(),'Office 未能导出，请检查对应软件是否可用，文件是否受保护。')
        return (path/'output.pdf').read_bytes(),'pdf'


def _mathml_fallback(s):
    """Use the local Office MathML importer for symbols TeXMath didn't understand."""
    import os
    from latex2mathml.converter import convert
    from lxml import etree as et
    from docx.oxml import parse_xml
    from docx.oxml.ns import qn
    for env in ('ProgramFiles','ProgramFiles(x86)'):
        if not os.getenv(env):continue
        xsl=Path(os.environ[env])/'Microsoft Office/root/Office16/MML2OMML.XSL'
        if not xsl.is_file():continue
        xml=et.fromstring(convert(s).encode(),parser=et.XMLParser(resolve_entities=False,no_network=True))
        if any('\\' in t for t in xml.itertext()):return None
        transform=et.XSLT(et.parse(str(xsl)),access_control=et.XSLTAccessControl.DENY_ALL)
        root=parse_xml(et.tostring(transform(xml)))
        return next(root.iter(qn('m:oMath')),None)


def office_math(formulas):
    from docx import Document
    from docx.oxml.ns import qn
    from paper_math import normalize_tex
    codes=list(dict.fromkeys(f['code'] for f in formulas if f['code']))
    if not codes:return {}
    result={}
    # Independent paragraphs ensure one malformed OCR result cannot swallow
    # the following equations. The lookup key stays identical to the editor.
    normalized=[re.sub(r'[\r\n]+',' ',normalize_tex(s)) for s in codes]
    def batch(indices):
        stream='\n\n'.join(f'PF{i} $'+normalized[i]+'$' for i in indices)
        try:
            d=Document(io.BytesIO(pandoc(stream,'markdown-raw_html-raw_tex')))
        except (InputError,subprocess.TimeoutExpired):
            if len(indices)>1:
                middle=len(indices)//2
                batch(indices[:middle])
                batch(indices[middle:])
            return
        for p in d.paragraphs:
            m=re.fullmatch(r'PF(\d+)\s*',p.text)
            if not m or int(m[1]) not in indices:continue
            objects=p._p.findall('.//'+qn('m:oMath'))
            if len(objects)==1 and objects[0].find('.//'+qn('m:t')) is not None:
                result[codes[int(m[1])]]=objects[0]
    batch(range(len(codes)))
    for k,s in zip(codes,normalized):
        if k in result or not s or len(s)>5000:continue
        try:
            obj=_mathml_fallback(s)
            if obj is not None and obj.find('.//'+qn('m:t')) is not None:result[k]=obj
        except Exception:
            # Unsupported TeX stays visible as a crop and editable source.
            continue
    return result


def clean(s):
    return re.sub(r'[\x00-\x08\x0b-\x0c\x0e-\x1f]','',s or '')


def spans(row):
    """Horizontal spans are explicit. A real empty cell is '', never None."""
    i=0
    while i<len(row):
        end=i+1
        while end<len(row) and row[end] is None:end+=1
        yield i,end,row[i]
        i=end


def header_rows(grid):
    if len(grid)>1 and any(x is None for x in grid[0]) and sum(bool(x) for x in grid[1])>=len(grid[0])*.7:
        return 2
    return 1


def _word_table(doc,grid):
    from docx.shared import Pt,RGBColor
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
    cols=max(map(len,grid))
    table=doc.add_table(rows=len(grid),cols=cols)
    table.style='Table Grid'
    table.autofit=False
    heads=header_rows(grid)
    weights=[1.0]*cols
    for row in grid:
        for i,j,v in spans(row):
            if j==i+1 and v:
                weights[i]=max(weights[i],min(2.2,(len(v)/8)**.46))
    total=sum(weights)
    for col,weight in zip(table.columns,weights):
        col.width=Pt(486*weight/total)
        for cell in col.cells:cell.width=col.width
    for i,row in enumerate(grid):
        tr=table.rows[i]
        if i<heads:tr._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
        if max((len(x or '') for x in row),default=0)<400:
            tr._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        cells=tr.cells
        for j,end,val in spans(row):
            c=cells[j] if end-j==1 else cells[j].merge(cells[end-1])
            c.text=clean(val)
            c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            shade=OxmlElement('w:shd')
            shade.set(qn('w:fill'),'D8EDE9' if i<heads else 'F1F6F6' if i%2 else 'FFFFFF')
            c._tc.get_or_add_tcPr().append(shade)
            for p in c.paragraphs:
                if len(grid)<=15 and i<len(grid)-1:p.paragraph_format.keep_with_next=True
                p.paragraph_format.space_before=Pt(2)
                p.paragraph_format.space_after=Pt(2)
                if j>0 and end-j==1:p.alignment=1
                for run in p.runs:
                    run.font.size=Pt(9.5 if cols<6 else 8.5 if cols<=10 else 7)
                    run.font.bold=i<heads
                    run.font.color.rgb=RGBColor.from_string('164640' if i<heads else '142933')


def word(content,formulas):
    from copy import deepcopy
    from docx import Document
    from docx.shared import Pt, Inches, RGBColor
    from docx.oxml.ns import qn
    from docx.enum.text import WD_TAB_ALIGNMENT
    d=Document()
    font=d.styles['Normal'].font
    font.name='Times New Roman'
    font.size=Pt(11)
    d.styles['Normal'].element.rPr.rFonts.set(qn('w:eastAsia'),'宋体')
    fmt=d.styles['Normal'].paragraph_format
    fmt.space_after=Pt(4)
    fmt.line_spacing=1.05
    fmt.widow_control=True
    for s in d.sections:
        s.left_margin=s.right_margin=Inches(.85)
        s.top_margin=s.bottom_margin=Inches(.75)
    objects=office_math(formulas)
    for num,blocks in enumerate(content):
        for i,(box,kind,parts) in enumerate(blocks):
            if kind=='table':
                _word_table(d,parts)
                continue
            p=d.add_paragraph()
            pf=p.paragraph_format
            if kind=='image':
                p.alignment=1
                w=min(box.width,480,box.width*570/max(box.height,1))
                p.add_run().add_picture(io.BytesIO(parts),width=Pt(w))
                if i+1<len(blocks) and blocks[i+1][1]=='line':
                    pf.keep_with_next=len(line_text(blocks[i+1][2]))<500
                continue
            number=None
            if kind=='equation':
                number=parts[0].get('number')
                pf.space_before=Pt(4)
                pf.space_after=Pt(6)
                pf.keep_together=True
                if number:
                    pf.tab_stops.add_tab_stop(Pt(242),WD_TAB_ALIGNMENT.CENTER)
                    pf.tab_stops.add_tab_stop(Pt(484),WD_TAB_ALIGNMENT.RIGHT)
                    p.add_run('\t')
                else:p.alignment=1
            for part in parts:
                if isinstance(part,str):p.add_run(clean(part))
                elif part['code'] in objects:p._p.append(deepcopy(objects[part['code']]))
                else:
                    p.add_run().add_picture(io.BytesIO(part['image']),width=Pt(min(part['rect'].width,430)))
                    run=p.add_run(' [待校对] '+clean(part['code']))
                    run.font.size=Pt(9)
                    run.font.color.rgb=RGBColor.from_string('9A4B1D')
            if number:p.add_run('\t('+number+')')
            if kind!='line':continue
            text=p.text.strip()
            caption=re.match(r'^(Fig(?:ure)?\.?|Table|图|表)\s*[\dIVX]+(?:[\s.:|、]|$)',text,re.I)
            heading=re.fullmatch(r'(?:[A-Z0-9.]+\.?\s+)?(?:Introduction|Abstract|Methods|Results|Methods and materials|Results and discussion|Discussion|Conclusions?|References|Acknowledg[e]?ments|Data availability|Author contributions|引言|摘要|结论|参考文献)',text,re.I)
            title=num==0 and i<7 and box.height>14 and box.width>205 and 8<=len(text)<=155 and not caption and not re.search(r'https?:|@|doi[.: ]|,\s*\w+\s*,',text,re.I)
            if title or heading:
                pf.keep_with_next=True
                pf.space_before=Pt(5)
                for run in p.runs:
                    run.font.size=Pt(16 if title else 13)
                    run.bold=True
            elif caption:
                if text.lower().startswith(('table','表')):pf.keep_with_next=True
                for run in p.runs:run.font.size=Pt(9.5)
    buf=io.BytesIO()
    d.save(buf)
    return buf.getvalue(),'docx'


def excel(content,formulas,ids):
    from openpyxl import Workbook
    from openpyxl.drawing.image import Image
    from openpyxl.styles import Alignment, PatternFill, Font
    from openpyxl.utils import get_column_letter
    book=Workbook()
    ws=book.active
    ws.title='公式 LaTeX'
    def header(sheet,n=1):
        sheet.freeze_panes=f'A{n+1}'
        sheet.sheet_view.showGridLines=False
        for i in range(1,n+1):
            for c in sheet[i]:
                c.fill=PatternFill('solid',fgColor='127E72' if i==1 else '236C67')
                c.font=Font(color='FFFFFF',bold=True)
                c.alignment=Alignment(wrap_text=True,vertical='center')
            sheet.row_dimensions[i].height=max(26,sheet.row_dimensions[i].height or 0)
    def value(cell,s,numeric=False):
        s=clean(s)
        number=s.strip().replace('−','-').replace('％','%')
        match=re.fullmatch(r'(-?(?:0|[1-9]\d*)(?:\.(\d+))?)(\s*%)?',number) if numeric else None
        if match and sum(c.isdigit() for c in match[1])<=15:
            cell.value=float(match[1]) if match[2] else int(match[1])
            if match[3]:
                cell.value/=100
            if match[2] or match[3]:
                places=len(match[2] or '')
                cell.number_format='0'+('.'+'0'*places if places else '')+('%' if match[3] else '')
        else:
            cell.value=s
            cell.data_type='s'
        cell.alignment=Alignment(wrap_text=True,vertical='center')
    ws.append(['原页码','类型','LaTeX 源码（可编辑）','原式截图 · 请核对','编号'])
    for k,w in zip('ABCDE',[12,14,74,54,12]):ws.column_dimensions[k].width=w
    header(ws)
    for idx,f in enumerate(formulas,2):
        ws.cell(idx,1,f['page'])
        ws.cell(idx,2,'表格内' if f.get('table') else ('独立公式' if f['display'] else '行内公式'))
        if f.get('number'):value(ws.cell(idx,5),'('+f['number']+')')
        value(ws.cell(idx,3),f['code'])
        pic=Image(io.BytesIO(f['image']))
        ratio=min(345/pic.width,105/pic.height,1)
        pic.width*=ratio
        pic.height*=ratio
        ws.add_image(pic,f'D{idx}')
        ws.row_dimensions[idx].height=min(400,max(48,pic.height*.8+8,(len(f['code'])//60+1)*18))
    if not formulas:
        ws.merge_cells('A2:C2')
        ws['A2']='当前选择的页面未提取到公式。'
    body=book.create_sheet('原文')
    body.append(['原页码','文本与行内 LaTeX'])
    header(body)
    body.column_dimensions['B'].width=115
    count=0
    for page,blocks in zip(ids,content):
        for box,kind,parts in blocks:
            if kind=='table':
                count+=1
                sh=book.create_sheet(f'表{count} · 第{page+1}页',count-1)
                heads=header_rows(parts)
                for i,row in enumerate(parts,1):
                    lines=1
                    for j,end,s in spans(row):
                        c=sh.cell(i,j+1)
                        value(c,s,i>heads)
                        if end>j+1:
                            sh.merge_cells(start_row=i,start_column=j+1,end_row=i,end_column=end)
                        else:
                            col=sh.column_dimensions[get_column_letter(j+1)]
                            col.width=min(54,max(15,col.width,len(s or '')*1.2+4))
                        text=s or ''
                        lines=max(lines,sum(1+len(t)//(44 if end==j+1 else 12*(end-j)) for t in text.split('\n')))
                        if i>heads and i%2==0:c.fill=PatternFill('solid',fgColor='EEF7F5')
                    sh.row_dimensions[i].height=min(400,18*lines+6)
                header(sh,heads)
            elif kind!='image':
                row=body.max_row+1
                body.cell(row,1,page+1)
                text=line_text(parts)
                value(body.cell(row,2),text)
                if kind=='equation' and parts[0].get('number'):
                    body.cell(row,2).value=text+'  ('+parts[0]['number']+')'
                body.row_dimensions[row].height=min(400,(1+len(text)//96)*17+7)
    if not count:
        body['D1']='无独立表格，可尝试按文字对齐检测。'
        body.column_dimensions['D'].width=46
    book.active=0
    buf=io.BytesIO()
    book.save(buf)
    return buf.getvalue(),'xlsx'


def line_text(parts):
    return ''.join(t if isinstance(t,str) else '$'+t['code']+'$' for t in parts)


def archive_pdf(doc):
    import shutil
    import os
    gs=Path(os.environ.get('PAPERFISH_GS', ROOT/'models'/'gs')).resolve()
    need(all((gs/p).is_file() for p in ('bin/gswin64c.exe','lib/PDFA_def.ps','iccprofiles/srgb.icc')),
         '请安装 Ghostscript，并将 PAPERFISH_GS 设为包含 bin、lib 和 iccprofiles 的目录。')
    with tempfile.TemporaryDirectory() as td:
        d=Path(td)
        (d/'in.pdf').write_bytes(save(doc))
        shutil.copy(gs/'iccprofiles'/'srgb.icc',d/'srgb.icc')
        ps=(gs/'lib'/'PDFA_def.ps').read_text(encoding='latin1').replace('(rgb.icc)','(srgb.icc)')
        (d/'profile.ps').write_text(ps,encoding='latin1')
        cmd=[str(gs/'bin'/'gswin64c.exe'),'-dPDFA=2','-dBATCH','-dNOPAUSE','-dSAFER',
             '--permit-file-read=srgb.icc','-sColorConversionStrategy=RGB','-sDEVICE=pdfwrite',
             '-dPDFACompatibilityPolicy=1','-sOutputFile=out.pdf','profile.ps','in.pdf']
        r=subprocess.run(cmd,cwd=d,capture_output=True,timeout=160,creationflags=NO_WINDOW)
        need(r.returncode==0,'归档转换失败。请检查文档和字体。')
        return (d/'out.pdf').read_bytes(),'pdf'


def ppt_slide(prs,pg,w,h,editable):
    from pptx.util import Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE
    page=pdf.open()
    page.insert_pdf(pg.parent,from_page=pg.number,to_page=pg.number)
    p=page[0]
    p.remove_rotation()
    scale=min(w/p.rect.width,h/p.rect.height)
    left,top=(w-p.rect.width*scale)/2,(h-p.rect.height*scale)/2
    s=prs.slides.add_slide(prs.slide_layouts[6])
    lines=[]
    if editable:
        for b in p.get_text('dict',flags=pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES)['blocks']:
            for line in b.get('lines',[]):
                if abs(line['dir'][0]-1)>.02:continue
                lines.append(line)
                p.add_redact_annot(line['bbox'],fill=False,cross_out=False)
        if lines:p.apply_redactions(images=0,graphics=0)
    pix=render(p)
    s.shapes.add_picture(io.BytesIO(pix.tobytes('png')),Pt(left),Pt(top),Pt(p.rect.width*scale),Pt(p.rect.height*scale))
    for line in lines:
        r=pdf.Rect(line['bbox'])
        shape=s.shapes.add_textbox(Pt(left+r.x0*scale),Pt(top+r.y0*scale),Pt(max(8,r.width*scale+5)),Pt(max(5,r.height*scale)))
        frame=shape.text_frame
        frame.word_wrap=False
        frame.auto_size=MSO_AUTO_SIZE.NONE
        frame.vertical_anchor=MSO_ANCHOR.MIDDLE
        frame.margin_left=frame.margin_right=frame.margin_top=frame.margin_bottom=0
        para=frame.paragraphs[0]
        for span in line['spans']:
            run=para.add_run()
            run.text=clean(span['text'])
            run.font.name=span['font'].split('+')[-1].split('-')[0]
            run.font.size=Pt(max(1,min(400,span['size']*scale*.96)))
            run.font.bold=bool(span['flags']&16)
            run.font.italic=bool(span['flags']&2)
            run.font.color.rgb=RGBColor.from_string(f"{span['color']&0xffffff:06X}")


def export_doc(tool,doc,ids,o):
    if tool=='pdfa':return archive_pdf(doc)
    if tool=='ppt':
        from pptx import Presentation
        from pptx.util import Pt
        prs=Presentation()
        w,h=doc[ids[0]].rect.width,doc[ids[0]].rect.height
        factor=900/max(w,h)
        w,h=w*factor,h*factor
        prs.slide_width,prs.slide_height=Pt(w),Pt(h)
        for i in ids:
            ppt_slide(prs,doc[i],w,h,o.get('layout')=='editable')
        buf=io.BytesIO()
        prs.save(buf)
        return buf.getvalue(),'pptx'
    if tool in ('summary','translate'):
        from language import process
        return process(tool,doc,ids,o)
    if tool=='word' and o.get('layout')=='original':
        from pdf2docx import Converter
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'out.docx'
            parser=Converter(stream=save(subset(doc,ids)))
            try:parser.convert(str(path),multi_processing=False)
            finally:parser.close()
            return path.read_bytes(),'docx'
    from mathocr import analyze
    content,formulas=[],[]
    for i in ids:
        blocks,eq=analyze(doc[i],o)
        content.append(blocks)
        formulas.extend(eq)
    if tool in ('word','excel') and o.get('bundle')=='both':
        return pack([('paper.docx',word(content,formulas)[0]),('paper.xlsx',excel(content,formulas,ids)[0])])
    if tool=='word':return word(content,formulas)
    if tool=='excel':return excel(content,formulas,ids)
    if tool=='latex':
        need(formulas,'没有识别到公式，请尝试降低检测阈值。')
        tex=['\\documentclass{article}','\\usepackage{amsmath,amssymb}','\\begin{document}']
        for f in formulas:
            tex.extend(['% Page '+str(f['page']),r'\[',f['code'],r'\]'])
        return '\n'.join(tex+['\\end{document}']).encode(),'tex'
    md=[]
    for i,blocks in zip(ids,content):
        md.append(f'\n<!-- Page {i+1} -->\n')
        for _,kind,parts in blocks:
            if kind=='table':
                for j,row in enumerate(parts):
                    md.append('| '+' | '.join((s or '').replace('\n',' ').replace('|','\\|') for s in row)+' |')
                    if not j:md.append('|'+'---|'*len(row))
                md.append('')
            elif kind=='equation':md.append('\n$$'+parts[0]['code']+'$$\n')
            elif kind!='image':md.append(line_text(parts))
    return '\n'.join(md).encode(),'md'
