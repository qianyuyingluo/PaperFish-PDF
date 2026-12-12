"""Reconcile formula detections with selectable PDF glyphs and normalize for Office."""
import re
import unicodedata
import pymupdf as pdf

# Some mathematical fonts have legacy encodings for parentheses.
_LABEL = re.compile(r'[\(（ð]\s*(\d+(?:\.\d+)*[a-zA-Z]?)\s*[\)）Þ]')
_FUNC = r'(?:arccos|arcsin|arctan|sinh|cosh|tanh|sin|cos|tan|exp|log|ln|lim|det|max|min)'
_GREEK = dict(zip('αβγδεζηθικλμνξοπρστυφχψω','alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi o pi rho sigma tau upsilon phi chi psi omega'.split()))
_GREEK.update({x.upper():_GREEK[x].title() for x in 'γδθλξπσυφψω'})
_GREEK.update({'ϕ':'varphi','ϵ':'varepsilon','ϑ':'vartheta','∂':'partial','∇':'nabla'})
_GREEK.pop('ο')


def normalize_tex(text):
    """Prefer commands supported by both Pandoc's TeXMath reader and LaTeX."""
    s=text.strip().strip('$').strip()
    for old,new in (('bf','mathbf'),('rm','mathrm'),('it','mathit'),('sf','mathsf'),('cal','mathcal'),('tt','mathtt')):
        s=re.sub(r'\{\s*\\'+old+r'\b\s*',lambda m:'\\'+new+'{',s)
        s=re.sub(r'\\'+old+r'\b\s*(?=\{)',lambda m:'\\'+new,s)
    # \boldmath is a text-mode switch. In an equation prefer a native bold symbol.
    s=re.sub(r'\\boldmath\b\s*(?=\{)',lambda m:r'\boldsymbol',s)
    s=re.sub(r'\\boldmath\b\s*(\\[A-Za-z]+|[A-Za-z0-9])\b',
             lambda m:r'\boldsymbol{'+m[1]+'}',s)
    def function(m):
        op=''.join(m[1].split())
        return '\\'+op+' ' if re.fullmatch(_FUNC,op) else r'\operatorname{'+op+'}'
    s=re.sub(r'\\operatorname\s*\{\s*([A-Za-z\s]+)\s*\}',function,s)
    # A terminal row delimiter can otherwise insert an extra matrix row.
    s=re.sub(r'\\\\\s*(?=\\end\{(?:[pvbBV]?matrix|array|aligned|cases)\})',' ',s)
    single=re.fullmatch(r'\\begin\{aligned\}(.*?)\\end\{aligned\}',s,re.S)
    if single and '\\\\' not in single[1] and r'\begin' not in single[1]:
        s=single[1].replace('&',' ').strip()
    # Collapse OCR-spaced names in math font commands, but preserve text spaces.
    s=re.sub(r'\\(mathrm|mathsf|mathbf|mathit)\s*\{([a-zA-Z0-9 ]{1,48})\}',
             lambda m:'\\'+m[1]+'{'+m[2].replace(' ','')+'}',s)
    return s


def glyph_lines(raw):
    lines=[]
    labels=[]
    for block in raw['blocks']:
        for ln in block.get('lines',[]):
            box=pdf.Rect(ln['bbox'])
            if box.is_empty:continue
            # Retain extraction order for rotated labels. Geometric centres avoid
            # losing adjacent letters when a glyph overhangs the detector box.
            chars=[]
            for sp in ln['spans']:
                math_font=bool(sp['flags']&2 or re.search('math|symbol|cmmi|cmsy|mthsy',sp['font'],re.I))
                for c in sp['chars']:
                    x,y,x1,y1=c['bbox']
                    chars.append(((x+x1)*.5,(y+y1)*.5,c['c'],math_font,x,x1))
            value=''.join(ch[2] for ch in chars).strip()
            match=_LABEL.fullmatch(value)
            if match:labels.append((box,match[1]))
            if value:lines.append((box,chars))
    return lines,labels


def label_for(r,labels,width,display=False):
    best=None
    for b,num in labels:
        # Full-column displays often put the tag on its own line just below
        # the right edge. Do not apply this rule to a short inline detection.
        below=(display and r.width>width*.24 and 0<=b.y0-r.y1<=b.height*.85
               and -b.width*.5<=b.x1-r.x1<=b.width*2)
        if below:
            score=b.height+b.y0-r.y1
            if best is None or score<best[0]:best=(score,b,num)
            continue
        if b.x0<r.x1-2 or b.x0-r.x1>width*.35:continue
        delta=abs((b.y0+b.y1-r.y0-r.y1)/2)
        if delta>max(b.height*.74,r.height*.46):continue
        score=delta+(b.x0-r.x1)*.04
        if best is None or score<best[0]:best=(score,b,num)
    return best[1:] if best else (None,None)


def overbar_artifacts(lines,formulas):
    """Find text-layer construction glyphs immediately above a recognized root.

    Some math fonts paint a rule as a row of ligatures and a left hook.
    Their baselines can lie outside the OCR box. Discard only that isolated
    run and a contiguous single hook; keep numbers and genuine text.
    """
    roots=[f['rect'] for f in formulas if r'\sqrt' in f['code']]
    if not roots:return set()
    skip=set()
    for b,chars in lines:
        if len(chars)<5:continue
        text=''.join(c[2] for c in chars).strip()
        if not re.fullmatch(r'([\ufb00-\ufb06\ue000-\uf8ff\ufffd])\1{4,}',text):continue
        if not any(r.x0<=b.x0 and b.x1<=r.x1+2 and abs(b.y1-r.y0)<=b.height for r in roots):continue
        skip.add(tuple(b))
        for hook,items in lines:
            if len(items)!=1 or abs(hook.x1-b.x0)>1 or abs(hook.y0-b.y0)>.8:continue
            if abs(hook.height-b.height)<1:skip.add(tuple(hook))
    return skip


def evidence(r,lines):
    result=[]
    for b,chars in lines:
        if b.y1<r.y0 or b.y0>r.y1 or b.x1<r.x0 or b.x0>r.x1:continue
        for ch in chars:
            if r.x0<=ch[0]<=r.x1 and r.y0<=ch[1]<=r.y1:result.append(ch)
    text=unicodedata.normalize('NFKC',''.join(c[2] for c in result)).strip()
    return text,any(c[3] for c in result)


def prose_fragment(r,lines,text,font):
    """Reject an upright fragment within a longer word, including large drop caps."""
    if font or not re.fullmatch('[a-zA-Z]{1,4}',text):return False
    for b,chars in lines:
        if not b.intersects(r):continue
        raw=''.join(c[2] for c in chars)
        for word in re.finditer('[a-zA-Z]{3,}',raw):
            letters=chars[word.start():word.end()]
            inside=sum(r.x0<=ch[0]<=r.x1 and r.y0<=ch[1]<=r.y1 for ch in letters)
            if 0<inside<len(letters) and not any(c[3] for c in letters):return True
    return False


def crop_bounds(r,page_rect,label=None,padding=.7):
    clip=(r+(-padding,-padding,padding,padding)) & page_rect
    if label is not None and label.y0<r.y1 and clip.x1>label.x0-1.5:
        # Even a partial parenthesis can look like an additional coefficient.
        clip.x1=max(clip.x0+1,label.x0-1.5)
    return clip


def suspect_tex(code):
    # Single-letter text accents are frequent OCR artifacts in math mode.
    return not code or bool(re.search(r'\\[bdloh]\b',code)) or code.count('{')!=code.count('}')


def inline_candidate(text,math_font,has_table=False):
    if not text:return not has_table
    s=re.sub(r'\s+','',text)
    if _LABEL.fullmatch(s) or re.fullmatch(r'[\d\s.,•·+\-−–%\[\]:;()<>≤≥×/]+',s):return False
    if re.fullmatch(r'[A-Za-z]{3,}[0-9,–\-]*[.,;]?',s) and not math_font:return False
    if re.fullmatch(r'(?:[A-Za-z]+\s+){2,}[A-Za-z]+\.?',text) and not math_font:return False
    if has_table and not (math_font or re.search(r'[α-ωΑ-Ω∫∂∑√=]',s)):return False
    return True


def native_symbol(text):
    # Small, isolated variables are often more accurately read from the font
    # than from a thumbnail of a single glyph.
    if len(text)!=1:return ''
    if text in _GREEK:return '\\'+_GREEK[text]
    if re.fullmatch('[A-Za-z]',text):return text
    return ''


def reconcile(code,text):
    src=''.join(text.split())
    # Preserve the letter in an italic variable when OCR suggests a text accent.
    # This only acts on model predictions, never on user-entered LaTeX.
    if src and re.search(r'\\[dblo]\b',code):
        if re.search(r'(?<![a-zA-Z])l',src):
            code=re.sub(r'\\l\b(?=\s*[_^=])','l',code)
        def unaccent(m):
            accent,var=m.groups()
            if var in src and accent not in src and accent+var not in src:
                return var
            return m[0]
        code=re.sub(r'\\([db])\b\s+([a-zA-Z])\b',unaccent,code)
    # Only resolve ambiguities corroborated by the underlying text layer.
    if re.search('=0[,.;]?$' ,src):
        code=re.sub(r'=\s*(?:\\(?:mathbf|mathrm)\{\s*O\s*\}|O)(?=\s*[,.;]?\s*$)','=0',code)
    op=re.match('^('+_FUNC+r')(?=[α-ωA-Za-z(ð])',src)
    if op and op[1] not in code.replace(' ','') and code:
        symbol=native_symbol(src[op.end()])
        if symbol and code.lstrip(' {').startswith(symbol):
            code='\\'+op[1]+' '+code
    return code


def expand_function(r,lines):
    # Extend a partial detection left when the PDF text contains a complete
    # immediately adjacent trig/log operator, instead of cutting it in two.
    for b,chars in lines:
        if not b.intersects(r) or b.x0>=r.x0:continue
        prefix=[c for c in chars if c[0]<r.x0 and r.y0<=c[1]<=r.y1]
        before=''.join(c[2] for c in prefix)
        match=re.search(r'(?<![A-Za-z])('+_FUNC+r')\s*$',before)
        if match and r.x0-prefix[match.end(1)-1][5]<max(3,b.height*.38):
            return pdf.Rect(prefix[match.start()][4],r.y0,r.x1,r.y1)
    return r


def missing_displays(lines,labels,detections,width,excluded):
    """Recall isolated, numbered expressions missed by the detector.

    Starting at the label, look along its line for a short mathematical run
    separated by whitespace. Stop at the gutter, a caption or prose.
    """
    for b,num in labels:
        cy=(b.y0+b.y1)*.5
        if b.x1<width*.3 or any(b.intersects(r) for r in excluded):continue
        if any(label_for(r,[(b,num)],width,display)[1] for r,display in detections):continue
        # Distinguish a right-hand column from a full-width equation by
        # checking for lines on the opposite side of the gutter.
        xmin=0
        if b.x0>width*.66 and sum(1 for box,_ in lines if box.x0>width*.46 and box.width>width*.24)>3:
            xmin=width*.48
        nearby=[(box,chars) for box,chars in lines if box.x0>=xmin-2 and box.x1<b.x0-1
                and abs((box.y0+box.y1)*.5-cy)<b.height*3.2]
        h=max(4,b.height)
        same=[box for box,_ in nearby if box.y0-.15*h<=cy<=box.y1+.15*h]
        if not same:continue
        area=pdf.Rect(same[0])
        for box in same[1:]:area|=box
        if area.width>width*.77 or b.x0-area.x1<.35*h:continue
        for _ in range(3):
            for box,chars in nearby:
                if box.width>area.width+2*h:continue
                if (area+(-h*.55,-h*.31,h*.55,h*.31)).intersects(box):
                    area|=box
        text,font=evidence(area,nearby)
        if not re.search(r'[=≈≡∝≃∑∏∫∂√≤≥]',text) and not (font and re.search('[+−/^]',text)):continue
        if len(re.findall(r'[a-zA-Z]{4,}',text))>=3:continue
        if any(area.intersects(r) for r in excluded):continue
        if any((r&area).get_area()>.5*area.get_area() for r,_ in detections):continue
        yield area,True
