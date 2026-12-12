import base64
import io
import re
import secrets
import zipfile
from functools import lru_cache

from PIL import Image, ImageOps, ImageChops, ImageEnhance
import pymupdf as pdf

class InputError(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise InputError(message)


def read_pdf(raw, password=''):
    try:
        doc = pdf.open(stream=raw, filetype='pdf')
    except Exception:
        raise InputError('无法打开 PDF，请检查是否损坏或格式有误。')
    if doc.needs_pass:
        need(password and doc.authenticate(password), '文件已加密，请输入正确的原密码，或先用「PDF 解密」。')
    need(doc.page_count, 'PDF 中没有页面。')
    return doc


def save(doc, **opts):
    need(len(doc), '请至少保留一页。')
    return doc.tobytes(garbage=4, deflate=True, use_objstms=1, **opts)


def pages(spec, count, required=False):
    spec = re.sub(r'\s+', '', str(spec or '')).replace('，', ',').replace('–','-')
    if not spec:
        need(not required, '请输入页码或页码范围。')
        return list(range(count))
    result = []
    for part in spec.split(','):
        need(re.fullmatch(r'\d{1,8}(-\d{1,8})?',part), '页码格式示例 1,3-5,8')
        nums = list(map(int, part.split('-')))
        a,b = nums[0],nums[-1]
        need(1 <= min(a,b) and max(a,b) <= count, f'页码超出范围，文件共 {count} 页。')
        step = 1 if a <= b else -1
        result.extend(range(a-1, b-1+step, step))
    return result


def subset(doc, indexes):
    need(indexes, '请至少保留一页。')
    dest = pdf.open()
    for n in indexes:
        dest.insert_pdf(doc, from_page=n, to_page=n)
    return dest


def pack(items):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, value in items:
            z.writestr(name, value)
    return buf.getvalue(), 'zip'


def render(page, dpi=144, edge=5000, clip=None):
    ratio = min(dpi/72, edge/max(page.rect.width,page.rect.height))
    return page.get_pixmap(matrix=pdf.Matrix(ratio,ratio),clip=clip,colorspace=pdf.csRGB)


def preview(data,o):
    doc = read_pdf(data,o.get('password'))
    start = max(0,int(o.get('from',0)))
    details = []
    for i in range(start,min(len(doc),start+min(int(o.get('limit',1)),48))):
        pg=doc[i]
        extra={}
        if o.get('edit'):
            from pdf_editor import prepare_preview
            extra=prepare_preview(pg,o.get('remove'))
            if extra.get('objects') or o.get('remove'):
                # Drop cached image locations and transparency groups of the old layer.
                pg=doc.reload_page(pg)
        pix=render(pg,200,min(1600,int(o.get('edge',260))))
        details.append({**extra,'n':i,'w':pg.rect.width,'h':pg.rect.height,
                        'img':base64.b64encode(pix.tobytes('jpeg',jpg_quality=83)).decode()})
    result = {'count':len(doc),'pages':details}
    if o.get('forms'):
        result['fields']=[dict(n=p.number,id=w.xref,name=w.field_name,value=w.field_value or '',
                          kind=w.field_type,choices=w.choice_values or [],on=w.on_state() if w.field_type in (2,5) else '')
                          for p in doc for w in p.widgets()]
    return result


def images_pdf(items,o):
    doc=pdf.open()
    for item in items:
        try:
            img=ImageOps.exif_transpose(Image.open(io.BytesIO(item)))
            img.load()
        except Exception:
            raise InputError('图片无法读取，请选择 JPG、PNG、WebP 或 BMP。')
        if img.mode not in ('RGB','L'):
            rgba=img.convert('RGBA')
            img=Image.new('RGB',img.size,'white')
            img.paste(rgba,mask=rgba.getchannel('A'))
        buf=io.BytesIO()
        img.save(buf,format='PNG')
        w,h=img.size
        if o.get('size')=='a4':
            w,h=(595,842) if w<=h else (842,595)
        else:
            scale=min(.75,14000/max(w,h))
            w,h=w*scale,h*scale
        p=doc.new_page(width=w,height=h)
        m=min(int(o.get('margin',0)),w/4,h/4)
        p.insert_image((m,m,w-m,h-m),stream=buf.getvalue())
    return save(doc),'pdf'


def stamp(p,o,number=False):
    p.remove_rotation()
    w,h=p.rect.width,p.rect.height
    if number:
        start=int(o.get('start',1))
        text=str(p.number+start)
        if o.get('style')=='total':
            text+=f' / {len(p.parent)+start-1}'
        sz=min(12,h*.04,w*.08)
        width=pdf.get_text_length(text,fontsize=sz)
        pos=o.get('position','bottom')
        x=w-width-22 if 'right' in pos else (w-width)/2
        p.insert_text((max(1,x),sz*1.7 if 'top' in pos else h-sz*1.3),text,fontsize=sz,color=(.23,.26,.32))
    else:
        text=o.get('text','').strip()
        need(text,'请输入水印文字。')
        size=min(int(o.get('size',46)),w*.82/len(text),h*.2)
        x,y=w/2,h/2
        rgb=tuple(v/255 for v in bytes.fromhex(o.get('color','#4c6375').strip('#')))
        p.insert_text((x-len(text)*size/2,y+size*.32),text,fontname='china-s',fontsize=size,
                      morph=(pdf.Point(x,y),pdf.Matrix(int(o.get('angle',30)))),
                      color=rgb,fill_opacity=int(o.get('opacity',25))/100)


@lru_cache(maxsize=1)
def recognizer():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR(intra_op_num_threads=4,inter_op_num_threads=1)


def ocr_lines(p):
    pix=render(p,180,2400)
    result,_=recognizer()(pix.tobytes('png'))
    for poly,text,score in result or []:
        xs,ys=zip(*poly)
        yield pdf.Rect(min(xs)*p.rect.width/pix.width,min(ys)*p.rect.height/pix.height,
                       max(xs)*p.rect.width/pix.width,max(ys)*p.rect.height/pix.height),text


def compare(doc,other):
    out=pdf.open()
    for i in range(max(len(doc),len(other))):
        def shot(d):
            if i>=len(d):return Image.new('RGB',(1,1),'white')
            pix=render(d[i],120,2200)
            return Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
        a,b=shot(doc),shot(other)
        w,h=max(a.width,b.width),max(a.height,b.height)
        pair=Image.new('RGB',(2*w+8,h),'white')
        pair.paste(a,(0,0))
        pair.paste(b,(w+8,0))
        mask=ImageChops.difference(pair.crop((0,0,w,h)),pair.crop((w+8,0,2*w+8,h))).convert('L').point(lambda v:125 if v>30 else 0)
        pair.paste('#ff493a',(0,0,w,h),mask)
        pair.paste('#09bc84',(w+8,0,w*2+8,h),mask)
        pair.paste('#e1e8ea',(w,0,w+8,h))
        buf=io.BytesIO()
        pair.save(buf,'PNG')
        p=out.new_page(width=pair.width*.6,height=h*.6)
        p.insert_image(p.rect,stream=buf.getvalue())
    return save(out),'pdf'


def convert(tool, data, o):
    raw=data[0]
    if tool in ('images','scan'):
        return images_pdf(data,o)
    if tool in ('docx','xlsx','pptx','html','tex'):
        from formats import import_doc
        return import_doc(tool,raw,o)
    doc=read_pdf(raw,o.get('password',''))
    n=len(doc)
    ids=pages(o.get('pages'),n,tool in ('extract','delete'))
    if tool=='merge':
        need(len(data)>1,'合并需要至少两个 PDF。')
        dest=pdf.open()
        for item in data:
            dest.insert_pdf(read_pdf(item))
        return save(dest),'pdf'
    if tool=='compare':
        need(len(data)==2,'请选择两个 PDF。')
        return compare(doc,read_pdf(data[1]))
    if tool=='split':
        if o.get('groups','').strip():
            groups=[pages(s,n,True) for s in re.split('[,，;；]',o['groups'])]
        else:
            k=max(1,int(o.get('step',1)))
            groups=[ids[i:i+k] for i in range(0,len(ids),k)]
        return pack((f'part_{i+1:03}.pdf',save(subset(doc,g))) for i,g in enumerate(groups))
    if tool=='compress':
        mode=o.get('mode','medium')
        if mode!='lossless':
            dpi,q=(90,48) if mode=='strong' else (150,75)
            doc.rewrite_images(dpi_threshold=dpi+10,dpi_target=dpi,quality=q,bitonal=False)
        result=save(doc,deflate_images=True,deflate_fonts=True,compression_effort=85)
        return min(result,raw,key=len),'pdf'
    if tool=='organize':
        seq=o.get('order') or []
        need(seq,'请至少保留一页。')
        doc.select([int(t['n']) for t in seq])
        for p,t in zip(doc,seq):
            p.set_rotation(p.rotation+int(t.get('angle',0)))
    elif tool=='extract':
        doc.select(ids)
    elif tool=='delete':
        keep=sorted(set(range(n))-set(ids))
        need(keep,'不能删除所有页面。')
        doc.select(keep)
    elif tool=='rotate':
        for i in ids:
            pg=doc[i]
            pg.set_rotation(pg.rotation+int(o.get('angle',90)))
    elif tool=='crop':
        for i in ids:
            p=doc[i]
            p.remove_rotation()
            a,b,c,d=[float(o.get(k,5))*72/25.4 for k in ('left','top','right','bottom')]
            r=p.cropbox
            need(min(a,b,c,d)>=0 and a+c<r.width and b+d<r.height,'裁剪量超出页面尺寸。')
            p.set_cropbox((r.x0+a,r.y0+b,r.x1-c,r.y1-d))
    elif tool=='watermark' and len(data)>1:
        img=Image.open(io.BytesIO(data[1])).convert('RGBA')
        img.thumbnail((2000,2000))
        img.putalpha(img.getchannel('A').point(lambda v:v*int(o.get('opacity',25))/100))
        img=img.rotate(int(o.get('angle',30)),expand=True,resample=Image.Resampling.BICUBIC)
        buff=io.BytesIO()
        img.save(buff,format='PNG')
        for i in ids:
            p=doc[i]
            p.remove_rotation()
            w,h=p.rect.width,p.rect.height
            p.insert_image((w*.2,h*.2,w*.8,h*.8),stream=buff.getvalue())
    elif tool in ('watermark','numbers'):
        for i in ids:
            stamp(doc[i],o,tool=='numbers')
    elif tool=='protect':
        pw=o.get('key','')
        need(pw and len(pw.encode())<=40,'请设置 1 到 40 字节的密码。')
        return save(doc,encryption=pdf.PDF_ENCRYPT_AES_256,user_pw=pw,owner_pw=secrets.token_hex(16)),'pdf'
    elif tool=='unlock':
        need(doc.needs_pass and o.get('password'), '此文件无需打开密码。')
        from pypdf import PdfReader, PdfWriter
        reader=PdfReader(io.BytesIO(raw),password=o['password'])
        buf=io.BytesIO()
        PdfWriter(clone_from=reader).write(buf)
        return buf.getvalue(),'pdf'
    elif tool=='toimg':
        fmt=o.get('format','jpg')
        if fmt=='embedded':
            seen=set()
            items=[]
            for i in ids:
                for item in doc[i].get_images(full=True):
                    xref=item[0]
                    if xref in seen or not xref:continue
                    info=doc.extract_image(xref)
                    if not info:continue
                    ext=info['ext']
                    items.append((f'page_{i+1:03}_{xref}.{ext}',info['image']))
                    seen.add(xref)
            need(items,'没有找到独立的嵌入图片。矢量图请用整页导出。')
            return pack(items)
        need(fmt in ('jpg','png'),'图片格式有误。')
        def shot(i):
            return render(doc[i],int(o.get('dpi',150)),7000).tobytes(fmt,jpg_quality=92)
        if len(ids)==1:return shot(ids[0]),fmt
        return pack((f'{j+1:03}_page_{i+1}.{fmt}',shot(i)) for j,i in enumerate(ids))
    elif tool=='text':
        content='\n\n'.join(doc[i].get_text(sort=True) for i in ids)
        need(content.strip(),'没有找到文本，请用 OCR 识别扫描件。')
        return content.encode('utf-8-sig'),'txt'
    elif tool=='ocr':
        texts=[]
        for i in ids:
            p=doc[i]
            p.remove_rotation()
            existing=p.get_text().strip()
            if existing and o.get('format')!='txt':
                texts.append(existing)
                continue
            for rect,text in ocr_lines(p):
                texts.append(text)
                size=min(rect.height*.85,rect.width/max(len(text),1))
                p.insert_text((rect.x0,rect.y1-rect.height*.12),text,fontname='china-s',fontsize=size,render_mode=3)
        need(texts,'没有识别到文字。')
        if o.get('format')=='txt':return '\n'.join(texts).encode('utf-8-sig'),'txt'
    elif tool=='edit' and 'editor' in o:
        from pdf_editor import edit_document
        edit_document(doc, o['editor'])
    elif tool in ('sign','edit','redact'):
        marks=o.get('marks',[])
        need(marks,'请先在预览上添加内容。')
        for idx in set(m['page'] for m in marks):
            p=doc[idx]
            if tool=='redact':
                from pdf_editor import forget_edits
                forget_edits(p)
            p.remove_rotation()
            for m in marks:
                if m['page']!=idx:continue
                if tool=='redact':
                    r=pdf.Rect(*m['rect'])*pdf.Matrix(p.rect.width,p.rect.height)
                    p.add_redact_annot(r,fill=(0,0,0),cross_out=False)
                else:
                    p.insert_image(p.rect,stream=base64.b64decode(m['image'].split(',')[-1]),keep_proportion=False)
            if tool=='redact':p.apply_redactions()
        if tool=='redact':
            doc.set_metadata({})
            doc.del_xml_metadata()
    elif tool=='forms':
        changes=o.get('fields',{})
        need(changes,'没有找到可填写的表单项。')
        for p in doc:
            for widget in p.widgets():
                key=str(widget.xref)
                if key in changes:
                    widget.field_value=changes[key]
                    widget.update()
    elif tool in ('word','excel','ppt','md','latex','pdfa','summary','translate'):
        from formats import export_doc
        return export_doc(tool,doc,ids,o)
    elif tool!='repair':
        raise InputError('无法识别该工具。')
    return save(doc),'pdf'
