"""Layout recovery for scholarly PDFs (all coordinates are in page points).

Find captioned graphics from actual PDF paint and the text surrounding each
caption. Reflow independent columns between spanning blocks, preserving rich
objects in the line runs and never interpreting an image as ordinary text.
"""
from collections import Counter
from dataclasses import dataclass
from statistics import median
import re

import pymupdf as pdf


_FIG = re.compile(
    r'^\s*(?:fig(?:ure)?s?\.?|图|圖|図|abb\.?|figura|sch(?:eme)?\.?)\s*'
    r'(?:[a-z]?\d+(?:[.\-]\d+)*|[ivxlcdm]+|[一二三四五六七八九十]+)'
    r'(?=$|\W|[\u3400-\u9fff])', re.I)
_TAB = re.compile(r'^\s*(?:table|表|tab\.?)\s*([a-z]?\d+|[ivxlcdm]+|[一二三四五六七八九十]+)\b', re.I)
_VERB = re.compile(r'^(?:depicts?|demonstrates?|is|shows?|illustrates?|provides?|describes?|reports?|presents?|displays?|summarizes?|we|is|and|of|in|as|was|has|for|can)\b', re.I)
_CJK = re.compile(r'[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]')
_LIST = re.compile(r'^(?:\[\d+\]|\d+\.\s|[•●▪◦]|[A-Z]\.\s|[IVXLCDM]+\.\s)')
_STOP = re.compile(r'[.!?:。！？：;；]([)"”’\]]*)$')


def _cx(b):
    return (b.x0 + b.x1) / 2


def _cy(b):
    return (b.y0 + b.y1) / 2


def _union(rects):
    r = pdf.Rect()
    for box in rects:
        r |= box
    return r


def _caption(text):
    m = _FIG.match(text)
    if not m:
        return False
    rest = text[m.end():].lstrip()
    return not (_VERB.match(rest) or rest.startswith(('所示', '显示')))


@dataclass
class _Line:
    box: pdf.Rect
    text: str
    size: float
    weight: bool
    source: int
    heading: bool = False
    caption: bool = False


def _gutter(boxes, width):
    """Vote for facing column edges instead of cutting the paper in half."""
    left = [r.x1 for r in boxes if .37 * width < r.x1 < .56 * width and r.width > width * .21]
    right = [r.x0 for r in boxes if .42 * width < r.x0 < .65 * width and r.width > width * .21]
    if len(left) < 2 or len(right) < 2:
        return None
    bin_size = max(width / 240, 1)
    def groups(points):
        return Counter(round(x / bin_size) for x in points).most_common(6)
    candidates = []
    for x, a in groups(left):
        for y, b in groups(right):
            gap = (y - x) * bin_size
            if 0 < gap < .115 * width and min(a, b) >= 2:
                candidates.append((min(a, b) * 3 + a + b, (x + y) * bin_size / 2))
    return max(candidates)[1] if candidates else None


def _margin_key(box, text, page):
    """Compare short running heads only within the outer page bands."""
    if not text.strip():
        return None
    if box.y1 < .085 * page.height:
        side = 'top'
    elif box.y0 > .915 * page.height:
        side = 'bottom'
    elif (box.x1 < page.width*.055 or box.x0 > page.width*.945) and box.height > .3 * page.height:
        side = 'side'
    else:
        return None
    # Strip a page index at a separator, not the numbers of section titles.
    key = re.sub(r'^\d+\s*[–—|]\s*|\s*[–—|]\s*\d+$', '', text.strip())
    if len(key) < 5 or not any(c.isalpha() for c in key):
        return None
    return side, ' '.join(key.split())


def _running_margins(p):
    doc = p.parent
    if doc is None or len(doc)<3:
        return {}
    cached = getattr(doc, '_pf_repeated_margins', None)
    if cached is not None:
        return cached
    occurrences = {}
    for i in range(min(9,len(doc))):
        page = doc[i]
        for block in page.get_text('dict', flags=pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES)['blocks']:
            for line in block.get('lines', []):
                key = _margin_key(pdf.Rect(line['bbox']), ''.join(s['text'] for s in line['spans']), page.rect)
                if key:
                    occurrences.setdefault(key,set()).add(i)
    cached = {k:min(v) for k,v in occurrences.items() if len(v)>=3}
    doc._pf_repeated_margins = cached
    return cached


class _Layout:
    def __init__(self, p):
        self.page = p.rect
        w, h = self.page.width, self.page.height
        self.lines = []
        self.by_box = {}
        self.rotated = []
        self.margin_artifacts = set()
        repeated = _running_margins(p)
        info = p.get_text('dict', flags=pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES)
        for ib, block in enumerate(info.get('blocks', ())):
            for line in block.get('lines', ()):
                if abs(line.get('dir', (1, 0))[1]) > .1:
                    tilted = pdf.Rect(line['bbox'])
                    self.rotated.append(tilted)
                    key = _margin_key(tilted, ''.join(s['text'] for s in line['spans']), self.page)
                    if key in repeated and p.number > repeated[key]:
                        self.margin_artifacts.add(tuple(tilted))
                    if ((tilted.x1 < self.page.width*.04 or tilted.x0>self.page.width*.96)
                        and not any(any(c.isalpha() for c in s['text']) for s in line['spans'])):
                        self.margin_artifacts.add(tuple(tilted))
                    continue
                spans = line['spans']
                text = ''.join(s['text'] for s in spans).strip()
                if not text:
                    continue
                box = pdf.Rect(line['bbox'])
                if not box.intersects(self.page):
                    continue
                span = max(spans, key=lambda s: len(s['text']))
                entry = _Line(box, text, span['size'], bool(span['flags'] & 16), ib)
                entry.caption = _caption(text)
                self.lines.append(entry)
                self.by_box[tuple(box)] = entry
        self.lines.sort(key=lambda x: x.box.y0)
        dense = [x for x in self.lines if x.box.width >= .21 * w and len(x.text) >= 20]
        self.body = median(x.size for x in dense) if dense else h / 80
        self.split = _gutter([x.box for x in dense], w)
        for l in self.lines:
            l.heading = l.size > self.body * 1.15 or (l.weight and l.box.width < .38*w)
        self.headers = set()
        for l in self.lines:
            key = _margin_key(l.box, l.text, self.page)
            if key in repeated and (p.number > repeated[key] or key[0]=='top' and repeated[key]>0):
                self.headers.add(tuple(l.box))
            if l.box.y1 > h * .062 and l.box.y0 < h * .938:
                continue
            if (re.fullmatch(r'[—–−-]?\s*\d{1,5}\s*[—–−-]?', l.text) or
                (l.size < h*.018 and re.search(r'(?:doi\.org/|^doi:|©|[|]\s*(?:vol(?:ume)?|20\d\d)|^article$)', l.text, re.I))):
                self.headers.add(tuple(l.box))
        # When a page number is printed next to a running head, hide both.
        near = [_cy(l.box) for l in self.lines if tuple(l.box) in self.headers]
        for l in self.lines:
            if l.size < h*.018 and any(abs(_cy(l.box)-y) < .5*self.body for y in near):
                self.headers.add(tuple(l.box))


def _layout(p):
    value = getattr(p, '_pf_layout', None)
    if value is None:
        value = _Layout(p)
        p._pf_layout = value
    return value


def _raster(p):
    """Keep actual illustrations, excluding one-page scans and decorative dots."""
    rects = []
    area = p.rect.get_area()
    images = p.get_image_info()
    def in_margin(r):
        return r.height < p.rect.height*.055 and (r.y1 < p.rect.height*.085 or r.y0 > p.rect.height*.915)
    if any(in_margin(pdf.Rect(im['bbox'])) for im in images):
        images = p.get_image_info(hashes=True)
    for im in images:
        r = pdf.Rect(im['bbox']) & p.rect
        if r.width < 12 or r.height < 8 or r.get_area() > .80 * area:
            continue
        if im.get('width', 0) < 3 or im.get('height', 0) < 3:
            continue
        if in_margin(r) and im.get('digest') and p.parent is not None:
            # Suppress only identical repeated margin artwork. Never discard body panels.
            if not hasattr(p.parent, '_pf_margin_logos'):
                p.parent._pf_margin_logos = {}
            logos = p.parent._pf_margin_logos
            marker = (im['digest'],r.y1 < p.rect.height*.085)
            first = logos.setdefault(marker, p.number)
            if first < p.number:
                continue
            logos[marker] = p.number
        rects.append(r)
    return rects


def _caption_box(anchor, layout, rasters, paths):
    page = layout.page
    w, h = page.width, page.height
    mid = layout.split or w/2
    stop = anchor.box.y0 - .6
    left = _cx(anchor.box) < mid
    spans = anchor.box.x0 < mid - .025*w and anchor.box.x1 > mid + .025*w
    lines = layout.lines
    if stop < .055*h:
        return None

    def column(r):
        return (_cx(r) < mid) == left

    # Some journals split the caption under a full-width figure into two
    # columns. A new caption or ordinary body text on the other side vetoes it.
    if not spans:
        beside = [l for l in lines if l is not anchor and not column(l.box) and
                  abs(l.box.y0 - anchor.box.y0) < layout.body*.75]
        extends = any(r.x0 < mid-w*.02 and r.x1 > mid+w*.02 and
                      stop-h*.17 < r.y1 <= stop + 1 for r in rasters)
        facing_prose = any(not column(l.box) and stop-.12*h < l.box.y1 < stop and
                           l.box.width > .26*w and len(l.text) > 33 for l in lines)
        continuation = any(x.box.width > w*.21 and abs(x.size-anchor.size) < 1.6 for x in beside)
        spans = not any(x.caption for x in beside) and (extends or (continuation and not facing_prose))

    x0 = 0 if spans or left else mid
    x1 = w if spans or not left else mid
    prev = [l for l in lines if l.box.y1 <= stop+.5 and x0 < _cx(l.box) < x1]
    floor = .0
    for l in prev:
        r = l.box
        if tuple(r) in layout.headers or l.caption or _TAB.match(l.text):
            floor = max(floor, r.y1)
            continue
        long_text = len(l.text) >= 27 or (len(l.text) >= 12 and _CJK.search(l.text))
        if (long_text and r.width > w*.17 and l.size >= layout.body*.76 and
            not any(r.get_area() and (r & img).get_area() > r.get_area()*.8 for img in rasters)):
            floor = max(floor, r.y1)

    # Use the intervening paint to distinguish a true figure from a citation
    # at the start of a line. A single rule or the text of a formula is weak.
    if stop - floor < max(18, 2.1*layout.body):
        return None
    area = pdf.Rect(x0, floor+.5, x1, stop)
    pics = [r for r in rasters if _cy(r) >= area.y0 and _cy(r) < stop and x0 <= _cx(r) < x1]
    strokes = [r for r in paths if area.y0 < _cy(r) < stop and x0 <= _cx(r) < x1
               and not (r.width > .78*w and r.height < 1.3)]
    if not pics and len(strokes) < 4:
        return None
    paint = _union(pics + strokes)
    if paint.width < w*.07 or paint.height < layout.body*1.55 or stop-paint.y1 > max(.09*h,paint.height*.3):
        return None
    # Include overlaid labels, captions of panels and axis text. Stop above
    # the caption and keep a column figure away from unrelated prose.
    top = max(area.y0, paint.y0 - max(layout.body*3.5,paint.height*.09))
    labels = [l.box for l in prev if _cy(l.box) > top and l.box.y0 >= floor-.5]
    labels.extend(r for r in layout.rotated if x0 < _cx(r) < x1 and top < _cy(r) < stop)
    bound = _union([paint]+labels)
    if bound.width < w*.15 or bound.height < 20:
        return None
    return (bound + (-3,-3,3,3)) & area


def figures(p):
    """Return disjoint captioned panels and any remaining standalone images."""
    layout = _layout(p)
    rasters = _raster(p)
    anchors = [l for l in layout.lines if l.caption]
    boxes = []
    if anchors:
        # Expand swept lines by their stroke width to give them nonzero area.
        paths = []
        for path in p.get_cdrawings():
            if not path.get('rect'):
                continue
            r = pdf.Rect(path['rect'])
            if max(r.width, r.height) < .4 or r.get_area() > .85*p.rect.get_area():
                continue
            paths.append(r+(-.45,-.45,.45,.45))
        for l in anchors:
            zone = _caption_box(l,layout,rasters,paths)
            if zone and not any((b & zone).get_area() > .55*zone.get_area() for b in boxes):
                boxes.append(zone)
    p._pf_caption_figures = list(boxes)
    for r in sorted(rasters,key=lambda x:x.get_area(),reverse=True):
        if not any((b & r).get_area() > .65*r.get_area() for b in boxes):
            boxes.append(r)
    return sorted(boxes, key=lambda r:(r.y0,r.x0))



def _read_order(blocks, layout, split):
    """Sort independently within columns, restarting at spanning elements."""
    def by_y(t):
        r, kind, _ = t
        return (_cy(r) if kind == 'line' else r.y0, r.x0)

    def position(items):
        # PDF fragments on a common baseline may have slightly different
        # extents. Sort across that line before combining the adjacent runs.
        same = []
        y = None
        for b in items:
            new = by_y(b)[0]
            if y is None or abs(y-new) > layout.body*.26 or b[1] != 'line' or (same and same[0][1] != 'line'):
                yield from sorted(same, key=lambda a:a[0].x0)
                same = []
                y = new
            same.append(b)
        yield from sorted(same,key=lambda a:a[0].x0)

    blocks = sorted(blocks, key=by_y)
    if not split:
        yield position(blocks)
        return

    width = layout.page.width
    # Link wrapped parts of a spanning title/abstract to their original
    # text block. A short last line must stay with the rest of the paragraph.
    full = set()
    for r,kind,_ in blocks:
        m = layout.by_box.get(tuple(r))
        if kind == 'line' and m and r.x0 < split-width*.02 and r.x1 > split+width*.02:
            full.add(m.source)

    # A caption may be typeset in both columns under a single illustration.
    # Read both halves before returning to the body in the left column.
    breaks = []
    for r,kind,_ in blocks:
        if kind != 'image' or not (r.x0 < split < r.x1):
            continue
        anchor = next((l for l in layout.lines if l.caption and
                       0 <= l.box.y0-r.y1 < layout.body*2),None)
        if not anchor or anchor.box.x1 > split:
            continue
        right = next((l for l in layout.lines if l.box.x0 >= split and
                      abs(l.box.y0-anchor.box.y0)<layout.body*.6),None)
        if right:
            bottom = max(l.box.y1 for l in layout.lines if l.source in (right.source,anchor.source))
            breaks.append(bottom)
    breaks.sort(reverse=True)

    columns = [[], []]
    wide = []
    for item in blocks:
        r, kind, _ = item
        m = layout.by_box.get(tuple(r))
        gap = width * (.018 if kind == 'line' else .012)
        spanning = r.x0 < split - gap and r.x1 > split + gap
        spanning = spanning or (kind=='line' and m and m.source in full)
        end = breaks and _cy(r)>breaks[-1]
        if end:
            breaks.pop()
        if spanning or end:
            for col in columns:
                if col:
                    yield position(col)
            columns = [[],[]]
        if spanning:
            wide.append(item)
        else:
            if wide:
                yield position(wide)
                wide=[]
            columns[int(_cx(r) >= split)].append(item)
    if wide:
        yield position(wide)
    for col in columns:
        if col:
            yield position(col)


_LIGATURES = str.maketrans({'ﬀ':'ff', 'ﬁ':'fi', 'ﬂ':'fl', 'ﬃ':'ffi', 'ﬄ':'ffl',
                            'ﬅ':'st', 'ﬆ':'st', '\u00ad':'', '\u200b':''})


def _clean(parts):
    cleaned = []
    for t in parts:
        if isinstance(t, str):
            s = re.sub(r'\s+', ' ', t.translate(_LIGATURES))
            s = re.sub(r'ð([^ðÞ\n]{1,90})Þ', r'(\1)', s)
            if s:
                cleaned.append(s)
        else:
            cleaned.append(t)
    return cleaned


def _plain(parts):
    return ''.join(t if isinstance(t, str) else '\ufffc' for t in parts).strip()


def _join_runs(dst, src, gap, wrap=False):
    """Join text spans without coercing inline equations or losing identity."""
    if not src:
        return
    if not dst:
        dst.extend(src)
        return
    left, right = dst[-1], src[0]
    tail = left if isinstance(left, str) else ''
    head = right if isinstance(right, str) else ''
    insert = gap
    if tail[-1:].isspace() or head[:1].isspace():
        insert = False
    if head and head[0] in '.,:;!?)%]，。：；！？”、）':
        insert = False
    if tail and tail[-1] in '([（':
        insert = False
    if _CJK.search(tail[-1:]) and _CJK.search(head[:1]):
        insert = False
    if wrap and tail.endswith('-') and head[:1].islower():
        # Retain hyphens in likely compounds such as "multi-task" or "on-chip".
        if not re.search(r'\b(?:multi|cross|one|two|three|single|double|on|off|non|high|low|all|long|short|pre|post|self|real|full|end|state|of|the|out|to|in|well|deep|first|second|third|image|data|large|small|free|task|domain|layer|optical|time|space|inter|trans|light)-$',tail,re.I):
            dst[-1] = tail[:-1]
        insert = False
    if isinstance(left, str) and isinstance(right, str):
        dst[-1] += (' ' if insert else '') + right
        dst.extend(src[1:])
    else:
        if insert:
            dst.append(' ')
        dst.extend(src)


@dataclass
class _Row:
    box: pdf.Rect
    kind: str
    parts: object
    meta: object = None


def _rows(stream, layout):
    """Merge adjacent extraction fragments, superscripts and inline references."""
    row = None
    for box, kind, parts in stream:
        meta = layout.by_box.get(tuple(box))
        if kind != 'line':
            if row:
                yield row
                row = None
            yield _Row(box,kind,parts)
            continue
        parts = _clean(parts)
        # Extend the occupied baseline to include inline math that was
        # stored in a separate PDF text span. Keep the original line height.
        for atom in parts:
            if isinstance(atom, dict) and 'rect' in atom:
                r = atom['rect']
                box = pdf.Rect(min(box.x0,r.x0), box.y0, max(box.x1,r.x1), box.y1)
        if not _plain(parts):
            continue
        if row:
            old = row.box
            small = max(old.height,box.height) * .78 > min(old.height,box.height)
            tol = min(max(old.height,box.height),layout.body*1.45)
            same_row = abs(_cy(old)-_cy(box)) < (.58 if small else .32)*tol
            gap = max(box.x0-old.x1,old.x0-box.x1)
            if same_row and -.4*tol <= gap < tol*1.55:
                if box.x0 < old.x0:
                    _join_runs(parts,row.parts,gap>tol*.15)
                    row.parts = parts
                else:
                    _join_runs(row.parts,parts,gap>tol*.15)
                if box.width > old.width:
                    row.meta = meta
                row.box = old | box
                continue
            yield row
        row = _Row(box,kind,parts,meta)
    if row:
        yield row


def _continues(a,b,layout):
    prev, cur = a.box,b.box
    if max(prev.height,cur.height) < 1:
        return False
    h = min(layout.body*1.55, max(prev.height,cur.height))
    dy = _cy(cur)-_cy(prev)
    if dy < h*.48 or dy > 1.62*h or cur.y0-prev.y1 > .66*h:
        return False
    if abs(cur.x0-prev.x0) > 2.4*h:
        return False
    if a.meta and b.meta:
        if a.meta.heading != b.meta.heading or b.meta.caption:
            return False
        if abs(a.meta.size-b.meta.size) > .05*max(a.meta.size,b.meta.size):
            return False
    same = a.meta and b.meta and a.meta.source == b.meta.source
    s1,s2 = _plain(a.parts),_plain(b.parts)
    if _caption(s2) or _LIST.match(s2) or _TAB.match(s2):
        return False
    if prev.width < 4*h and not _caption(s1):
        return False
    if cur.x0-prev.x0 > .74*h and not _caption(s1):
        return False
    ended = _STOP.search(s1)
    if not same and (ended or (s2[:1].isupper() and prev.x1 < cur.x1 - h*1.5)):
        return False
    if ended and prev.x1 < cur.x1 - h*2.2:
        return False
    return bool(same or (prev.width >= h*7 and dy < h*1.42))


def arrange(blocks,p):
    """Return original rich block types in reading order with joined prose."""
    layout = _layout(p)
    blocks = [b for b in blocks if b[1]!='line' or (tuple(b[0]) not in layout.headers and tuple(b[0]) not in layout.margin_artifacts)]
    w = p.rect.width
    split = layout.split or _gutter([r for r,kind,_ in blocks if kind=='line'],w)
    ordered = []
    for stream in _read_order(blocks,layout,split):
        previous = None
        for row in _rows(stream,layout):
            box,kind,parts = row.box,row.kind,row.parts
            if kind != 'line':
                ordered.append((box,kind,parts))
                previous = None
                continue
            if previous and _continues(previous,row,layout):
                prev_box,_,joined = ordered[-1]
                _join_runs(joined,parts,True,True)
                ordered[-1] = (prev_box | box,kind,joined)
            else:
                ordered.append((box,kind,list(parts)))
            previous = row
    return ordered
