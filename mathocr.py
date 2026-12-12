"""Local Pix2Text detection and LaTeX decoding. No external requests."""
from pathlib import Path
from functools import lru_cache
import re
import numpy as np
from PIL import Image, ImageOps
import pymupdf as pdf
from engine import render, ocr_lines

ROOT = Path(__file__).parent/'models'


@lru_cache(maxsize=5)
def session(name):
    import onnxruntime as ort
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=4
    opts.inter_op_num_threads=1
    return ort.InferenceSession(str(ROOT/(name+'.onnx')),sess_options=opts,providers=['CPUExecutionProvider'])


@lru_cache(maxsize=2)
def tokenizer(name):
    from tokenizers import Tokenizer
    return Tokenizer.from_file(str(ROOT/(name+'.json')))


def detect(p,threshold=.36):
    import cv2
    pix=render(p,240,1408)
    img=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width,3)
    img=np.pad(img,((0,-pix.height%32),(0,-pix.width%32),(0,0)),constant_values=114)
    mat=img.transpose(2,0,1)[None].astype(np.float32)/255
    out=session('pix2text-mfd-1.5').run(None,{'images':mat})[0][0].T
    out=out[out[:,4:].max(axis=1)>threshold]
    if not len(out):return []
    boxes=out[:,:4].copy()
    boxes[:,:2]-=boxes[:,2:]/2
    scores=out[:,4:].max(axis=1)
    kept=cv2.dnn.NMSBoxes(boxes.tolist(),scores.tolist(),threshold,.38)
    items=[]
    for idx in kept:
        x,y,w,h=(float(v) for v in boxes[int(idx)])
        r=pdf.Rect(x,y,x+w,y+h)*pdf.Matrix(p.rect.width/pix.width,p.rect.height/pix.height)
        r &= p.rect
        if r.width<3 or r.height<3:continue
        items.append((r,bool(out[int(idx),5]>out[int(idx),4])))
    return sorted(items,key=lambda t:(round(t[0].y0/6),t[0].x0))


def recognize(img):
    img=ImageOps.expand(img.convert('RGB'),border=4,fill='white')
    a=np.asarray(img.resize((384,384),Image.Resampling.BICUBIC),dtype=np.float32)
    mat=(a.transpose(2,0,1)[None]/127.5-1).astype('float32')
    state=session('encoder_model').run(None,{'pixel_values':mat})[0]
    tokens=[1]
    for _ in range(420):
        scores=session('decoder_model').run(None,{'input_ids':np.array([tokens],dtype='int64'),
                                                   'encoder_hidden_states':state})[0][0,-1]
        idx=int(scores.argmax())
        if idx in (0,2):break
        tokens.append(idx)
        if len(tokens)>30 and tokens[-10:]==tokens[-20:-10]==tokens[-30:-20]:break
    code=tokenizer('tokenizer').decode(tokens,skip_special_tokens=True).strip()
    return code.replace('▁',' ').strip()


def inside(pt,rects):
    return any(pt in r for r in rects)


def scanned_tables(p,lines):
    """Recover ruled grids from a scanned page using connected line segments."""
    import cv2
    pix=render(p,170,2300)
    mat=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width,3)
    bw=cv2.threshold(cv2.cvtColor(mat,cv2.COLOR_RGB2GRAY),165,255,cv2.THRESH_BINARY_INV)[1]
    horizontal=cv2.morphologyEx(bw,cv2.MORPH_OPEN,np.ones((1,max(30,pix.width//24)),np.uint8))
    vertical=cv2.morphologyEx(bw,cv2.MORPH_OPEN,np.ones((max(25,pix.height//50),1),np.uint8))
    contours,_=cv2.findContours(cv2.bitwise_or(horizontal,vertical),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    def centers(nums):
        return [int(np.mean(x)) for x in np.split(nums,np.where(np.diff(nums)>5)[0]+1) if len(x)]
    for contour in contours:
        x,y,w,h=cv2.boundingRect(contour)
        if w<pix.width*.15 or h<45:continue
        xs=centers(np.where((vertical[y:y+h,x:x+w]>0).sum(axis=0)>h*.5)[0]+x)
        ys=centers(np.where((horizontal[y:y+h,x:x+w]>0).sum(axis=1)>w*.5)[0]+y)
        if min(len(xs),len(ys))<3:continue
        xs=[i*p.rect.width/pix.width for i in xs]
        ys=[i*p.rect.height/pix.height for i in ys]
        values=[['']*(len(xs)-1) for _ in ys[1:]]
        for rect,text in lines:
            mx,my=(rect.tl+rect.br)*.5
            i,j=int(np.searchsorted(ys,my))-1,int(np.searchsorted(xs,mx))-1
            if 0<=i<len(ys)-1 and 0<=j<len(xs)-1:
                values[i][j]=(values[i][j]+' '+text).strip()
        if sum(bool(s) for row in values for s in row)>=2:
            yield pdf.Rect(xs[0],ys[0],xs[-1],ys[-1]),values


def _equation_candidate(r, display, figures, anchored):
    """Reject graph ticks and annotations, but retain standalone formula bitmaps."""
    mid=(r.tl+r.br)*.5
    for graph in figures:
        if mid not in graph:continue
        if graph in anchored:return False
        ratio=(graph&r).get_area()/max(1,graph.get_area())
        if ratio<.48 or (not display and ratio<.78):return False
    return True


def _paragraph_lines(lines,blocks,masks,waiting):
    # Intersect masks at line granularity before classifying individual glyphs.
    # Avoid an O(glyphs x page regions) PyMuPDF geometry loop on dense papers.
    for box,chars in lines:
        hits=[tuple(r) for r in masks if r.intersects(box)]
        parts=[]
        for x,y,c,_,left,right in chars:
            if not any(l<=x<=r and t<=y<=b for l,t,r,b in hits):
                parts.append((left,c))
        if not ''.join(t[1] for t in parts).strip():continue
        for j,f in list(waiting.items()):
            r=f['rect']
            if (box.y0-1<=(r.y0+r.y1)/2<=box.y1+1 and
                box.x0-9<=r.x1 and box.x1+9>=r.x0):
                parts.append((r.x0,f))
                del waiting[j]
        segments=[]
        for _,part in sorted(parts,key=lambda t:t[0]):
            if isinstance(part,str) and segments and isinstance(segments[-1],str):
                segments[-1]+=part
            else:segments.append(part)
        # An OCR crop often reaches the inter-word spaces on either side.
        # Retain those exact separators without duplicating internal math spaces.
        for index,part in enumerate(segments):
            if not isinstance(part,dict):continue
            r=part['rect']
            covered=''.join(ch[2] for ch in chars if r.x0<=ch[0]<=r.x1 and r.y0<=ch[1]<=r.y1)
            if not covered.strip():continue
            if index and isinstance(segments[index-1],str) and covered[0].isspace():
                segments[index-1]=segments[index-1].rstrip()+' '
            if index+1<len(segments) and isinstance(segments[index+1],str) and covered[-1].isspace():
                segments[index+1]=' '+segments[index+1].lstrip()
        blocks.append((box,'line',segments))


def analyze(p,options):
    import io
    from paper_math import crop_bounds, suspect_tex, prose_fragment, overbar_artifacts
    from paper_layout import figures,arrange
    from paper_tables import detect_tables
    from paper_math import (glyph_lines, label_for, evidence, inline_candidate, native_symbol,
                            expand_function, normalize_tex, reconcile, missing_displays)
    if p.rotation:p.remove_rotation()
    raw=p.get_text('rawdict',flags=pdf.TEXTFLAGS_RAWDICT & ~pdf.TEXT_PRESERVE_IMAGES)
    lines,labels=glyph_lines(raw)
    scanned=not lines
    ocr=list(ocr_lines(p)) if scanned else []
    graphs=[] if scanned else list(figures(p))
    anchored=getattr(p,'_pf_caption_figures',[])
    if scanned:
        tables=[(r,'table',grid) for r,grid in scanned_tables(p,ocr)]
    else:
        tables=detect_tables(p,options.get('table','lines'),graphs)
    blocks=list(tables)
    cells=[t[0] for t in tables]
    graphs=[r for r in graphs if not any((r&t).get_area()>.52*r.get_area() for t in cells)]
    used_labels=[]
    formulas=[]
    edits=options.get('edits',{})
    candidates=[]
    if options.get('math','all')!='off':
        candidates=detect(p,float(options.get('confidence',.36)))
        recovered=[r for r,_ in missing_displays(lines,labels,candidates,p.rect.width,graphs+cells)]
        candidates=[(r,d) for r,d in candidates if not inside((r.tl+r.br)*.5,recovered)]
        candidates.extend((r,True) for r in recovered)
    for r,display in candidates:
        if not _equation_candidate(r,display,graphs,anchored):continue
        table=inside((r.tl+r.br)*.5,cells)
        label,number=label_for(r,labels,p.rect.width,display)
        if table or label in used_labels:label=number=None
        if number:display=True
        if options.get('math')=='display' and not display:continue
        if not display and not scanned:
            r=expand_function(r,lines)&p.rect
        if r.is_empty:continue
        text,font=evidence(r,lines)
        if not scanned and (not display or table) and not inline_candidate(text,font,table):continue
        if not number and (_is_annotation(text,r,display) or prose_fragment(r,lines,text,font)):continue
        clip=crop_bounds(r,p.rect,label)
        near_label=label is not None and label.y0<r.y1 and r.x1+.7>label.x0-1.5
        if near_label:clip=crop_bounds(r,p.rect,label,0)
        image=render(p,300 if near_label else 270,4800,clip).tobytes('png')
        signature=':'.join(map(str,[p.number]+[round(q*2) for q in r]))
        if signature in edits:
            code=edits[signature].strip().strip('$').strip()
        else:
            code=native_symbol(text) if not display and font else ''
            if not code:
                code=recognize(Image.open(io.BytesIO(image)))
                code=reconcile(normalize_tex(code),text)
                if suspect_tex(code):
                    # Tight crops avoid accents hallucinated from the adjacent line.
                    # Keep the original screenshot and fall back to review on failure.
                    for margin in (0,.3):
                        alt=crop_bounds(r,p.rect,label,margin)
                        pic=render(p,300,4800,alt).tobytes('png')
                        retry=reconcile(normalize_tex(recognize(Image.open(io.BytesIO(pic)))),text)
                        if not suspect_tex(retry) and len(retry)>=max(1,len(code)*.45):
                            code=retry
                            break
        if not code and not display:continue
        if table and re.fullmatch(r'[0-9.+%,\-\s]+',code):continue
        if label is not None:used_labels.append(label)
        formulas.append(dict(key=signature,page=p.number+1,rect=r,display=display,code=code,
                             number=number,image=image,table=table))
    # Treat a tightly fitted formula image as a formula, not a duplicate figure.
    graphs=[r for r in graphs if not any((r&f['rect']).get_area()>.46*r.get_area() for f in formulas)]
    for r in graphs:
        r=r&p.rect
        if r.width>=2 and r.height>=2:
            blocks.append((r,'image',render(p,180,4000,r).tobytes('png')))
    waiting={}
    for j,f in enumerate(formulas):
        if f['table']:continue
        if f['display']:blocks.append((f['rect'],'equation',[f]))
        else:waiting[j]=f
    masks=[f['rect'] for f in formulas]+graphs+cells+used_labels
    if scanned:
        for r,s in ocr:
            if not inside((r.tl+r.br)*.5,masks):blocks.append((r,'line',[s]))
    else:
        skip=overbar_artifacts(lines,formulas)
        _paragraph_lines([(box,chars) for box,chars in lines if tuple(box) not in skip],blocks,masks,waiting)
    for f in waiting.values():blocks.append((f['rect'],'equation',[f]))
    ordered=arrange(blocks,p)
    seq=[f for _,kind,parts in ordered if kind in ('equation','line') for f in parts if isinstance(f,dict)]
    included={f['key'] for f in seq}
    seq.extend(f for f in formulas if f['key'] not in included)
    return ordered,seq


def _is_annotation(text,r,display):
    # Small bare reference numbers and page callouts are not display equations.
    return (bool(text) and r.height<20 and re.fullmatch(r'[\d\s,–.()\[\]−-]+',text) is not None)
