"""Detect data grids using local vector rules and repeated text positions.

Returned rows use None only for columns covered by a left-hand cell.
A normal empty cell, including a continuation from a row above, is ''.
"""

from collections import defaultdict
from statistics import median
import re

import pymupdf as pdf


_CAPTION = re.compile(r'^(?:table|tab\.|fig(?:ure)?\.?|表|图)\s*(?:\d+|[IVX]+|[一二三四五六七八九十]+)', re.I)
_NUMBER = re.compile(r'^[<>≤≥~≈±+−\-]?\s*[\d.]+(?:[%‰]|[eE][+\-−]?\d+)?$')


def _overlap(a, b):
    return (a & b).get_area() / max(1, min(a.get_area(), b.get_area()))


def _rules(p):
    """Group horizontal rules with the same extent, allowing split paths."""
    lines = defaultdict(list)
    for path in p.get_cdrawings():
        for item in path['items']:
            if item[0] == 'l':
                (x, y), (x2, y2) = item[1:3]
                if abs(y-y2) < 0.6 and abs(x-x2) >= 6:
                    lines[round(y)].append((min(x,x2), max(x,x2)))
            elif item[0] == 're':
                x, y, x2, y2 = item[1]
                if x2-x >= 6:
                    lines[round(y)].append((x, x2))
                    if y2-y > 2:
                        lines[round(y2)].append((x, x2))

    for y, edges in sorted(lines.items()):
        merged = []
        for x, x2 in sorted(edges):
            if merged and x <= merged[-1][1]+2:
                merged[-1][1] = max(merged[-1][1], x2)
            else:
                merged.append([x, x2])
        for x, x2 in merged:
            if x2-x >= 12:
                yield y,x,x2


def _vector_boxes(p, figures, rules):
    groups = defaultdict(list)
    for y, x, x2 in rules:
        if x2-x < max(54, p.rect.width * .1):
            continue
        center = ((x+x2)/2, y)
        if any(center in r for r in figures):
            continue
        groups[round(x/3), round(x2/3)].append((y, x, x2))

    for group in groups.values():
        if len(group) < 3:
            continue
        # Split off page header/footer rules and distant independent tables.
        distances = [b[0]-a[0] for a,b in zip(group,group[1:]) if b[0]-a[0]>4]
        gap = max(70, 4*median(distances)) if len(distances) >= 3 else p.rect.height
        start = 0
        for end in range(1, len(group)+1):
            if end < len(group) and group[end][0]-group[end-1][0] <= gap:
                continue
            chunk = group[start:end]
            start = end
            if len(chunk) < 3 or chunk[-1][0]-chunk[0][0] < 12:
                continue
            if len(chunk) <= 4 and chunk[-1][0]-chunk[0][0] > p.rect.height*.78:
                # Repeated header, footer and figure rules can span a whole page.
                continue
            clip = pdf.Rect(min(t[1] for t in chunk)-3, chunk[0][0]-3,
                            max(t[2] for t in chunk)+3, chunk[-1][0]+3)
            yield clip & p.rect


def _ruled_grid(table):
    """Remove narrow empty double-rule gutters, respecting actual cell spans."""
    rows = table.rows
    values = table.extract()
    starts = [min(c[0] for c in column if c) for column in zip(*(r.cells for r in rows))]
    ends = starts[1:] + [table.bbox[2]]
    keep = [i for i,(x0,x1) in enumerate(zip(starts, ends))
            if x1-x0 >= 5 or any(row[i] for row in values)]
    grid = []
    for row, cells in zip(values,rows):
        if not any(row):
            continue
        line = []
        covered = -1
        for j in keep:
            cell = cells.cells[j]
            if cell is not None:
                covered = cell[2]
                line.append((row[j] or '').strip())
            else:
                line.append(None if starts[j] < covered-.5 else '')
        grid.append(line)
    return grid


def _credible(grid):
    if len(grid) < 2 or len(grid[0]) < 2:
        return False
    populated = [sum(bool(val) for val in row) for row in grid]
    complete = sum(n >= max(2, len(grid[0])*.6) for n in populated)
    # Alternating full-width notes and normal data rows are valid.
    if complete < max(2, len(grid)*.3):
        return False
    if any(sum(len((x or '').split()) for x in row) > 60 for row in grid):
        return False
    return True


def _lines(words, scale):
    """Cluster glyph runs by baseline first, then split at wide spaces."""
    bands = []
    for x, y, x2, y2, text, *_ in sorted(words, key=lambda w:(w[1]+w[3],w[0])):
        cy = (y+y2)/2
        if not bands or cy-bands[-1][0] > .46*scale:
            bands.append((cy, []))
        bands[-1][1].append((x,y,x2,y2,text))
    for cy, band in bands:
        row = []
        for x,y,x2,y2,s in sorted(band):
            if row and x-row[-1][0].x1 < scale*.64:
                box,content = row[-1]
                row[-1] = (box | pdf.Rect(x,y,x2,y2),
                           content + (' ' if x-box.x1 > .12*scale else '')+s)
            else:
                row.append((pdf.Rect(x,y,x2,y2),s))
        yield cy,row


def _aligned(a,b,scale):
    if len(a)!=len(b):
        return False
    for (u,_),(v,_) in zip(a,b):
        if min(abs(u.x0-v.x0),abs(u.x1-v.x1),abs(u.x0+u.x1-v.x0-v.x1)*.5)>scale*.64:
            return False
    return True


def _header_groups(header, row, scale):
    """Restore centered group headings above the individual column names."""
    if not (2 <= len(header) < len(row)):
        return None
    if any(_CAPTION.match(s) or _NUMBER.fullmatch(s) or len(s) > 45 for _,s in header):
        return None
    centers = [(r.x0+r.x1)/2 for r,_ in row]
    heads = [(r.x0+r.x1)/2 for r,_ in header]
    # A new title must align with a column or with the center of a column group.
    # Work right to left to allow an empty corner cell before the first title.
    end = len(row)
    result = [''] * end
    for j in range(len(header)-1, -1, -1):
        index = min(range(j, end),
                    key=lambda i: abs(heads[j] - (centers[i]+centers[end-1])/2))
        if abs(heads[j] - (centers[index]+centers[end-1])/2) > 1.7*scale:
            return None
        result[index:end] = [header[j][1]] + [None]*(end-index-1)
        end = index
    return result if None in result else None


def _tier(words, anchors, scale):
    """Join wrapped labels inside a header band and project them onto columns."""
    labels=[]
    for _,parts in _lines(words,scale):
        for rect,text in parts:
            idx = next((i for i,(box,_) in enumerate(labels)
                        if min(box.x1,rect.x1)-max(box.x0,rect.x0) >
                        .35*min(box.width,rect.width)),None)
            if idx is None:
                labels.append((rect,text))
            else:
                box,prev = labels[idx]
                labels[idx]=(box|rect,prev+' '+text)
    labels.sort(key=lambda t:t[0].x0)
    row=['']*len(anchors)
    # Each centered group title may span several child columns. Leave
    # preceding columns blank when their label belongs to the tier above.
    end=len(row)
    for rect,text in reversed(labels):
        if not end:
            return None
        center=(rect.x0+rect.x1)*.5
        last=min(end-1,sum(x<center for x in anchors))
        if last+1<end:
            end=last+1
        start=min(range(end),key=lambda j:abs((anchors[j]+anchors[end-1])*.5-center))
        # A missing column in a lower tier is not a spanning label.
        direct=min(range(end),key=lambda j:abs(anchors[j]-center))
        if abs(anchors[direct]-center)<scale:
            start=direct
            end=direct+1
        row[start:end]=[text]+[None]*(end-start-1)
        end=start
    return row


def _sparse_grid(clip, words, rules):
    """Read booktabs-style tables, including rows with different missing cells."""
    if len(words)<6:
        return None
    scale=median(w[3]-w[1] for w in words)
    bars=sorted({y for y,x,x2 in rules if clip.y0<=y<=clip.y1
                 and x<=clip.x0+6 and x2>=clip.x1-6})
    if not 3<=len(bars)<=5 or scale<1:
        return None
    top,divider,bottom=bars[0],bars[-2],bars[-1]
    body=[w for w in words if divider<(w[1]+w[3])*.5<bottom]
    rows=[row for _,row in _lines(body,scale)]
    if len(rows)<2 or min(map(len,rows))<2:
        return None
    if sum(bool(_NUMBER.fullmatch(s)) for row in rows for _,s in row)<len(rows):
        return None
    # Infer column locations from all rows, so no single row has to be complete.
    clusters=[]
    for box,s in sorted((pair for row in rows for pair in row),key=lambda item:item[0].x0):
        center=(box.x0+box.x1)*.5
        match=next((c for c in clusters if any(
            min(abs(center-(b.x0+b.x1)*.5),abs(box.x0-b.x0),abs(box.x1-b.x1))
            <=scale*.63 for b in c)),None)
        if match is None:
            clusters.append([box])
        else:
            match.append(box)
    anchors=sorted(median((r.x0+r.x1)*.5 for r in c) for c in clusters)
    if len(anchors)<2 or len(anchors)>max(map(len,rows))*1.6:
        return None
    if sum(len(c)>1 for c in clusters)<2:
        return None
    bounds=[top]
    for y,x,x2 in rules:
        if (bounds[-1]+scale<y<divider-scale and x>=clip.x0 and x2<=clip.x1
                and x2-x>scale*2):
            bounds.append(y)
    bounds.append(divider)
    grid=[]
    for a,b in zip(bounds,bounds[1:]):
        header=[w for w in words if a<(w[1]+w[3])*.5<b]
        if not header:
            continue
        line=_tier(header,anchors,scale)
        if not line:
            return None
        grid.append(line)
    if not grid or any(_CAPTION.match(s or '') for s in grid[0]):
        return None
    for row in rows:
        line=['']*len(anchors)
        for rect,text in row:
            idx=min(range(len(anchors)),key=lambda j:abs(anchors[j]-(rect.x0+rect.x1)*.5))
            if line[idx]:
                return None
            line[idx]=text
        grid.append(line)
    if sum(bool(s) for row in grid for s in row)<.4*len(grid)*len(anchors):
        return None
    return pdf.Rect(clip.x0+3,top,clip.x1-3,bottom),'table',grid


def _text_candidates(words,figures,relaxed):
    """Find rows with stable left, right or centered anchors without grid lines."""
    if len(words)<6:
        return
    scale = median(w[3]-w[1] for w in words)
    if scale < 1:
        return
    bands = list(_lines(words,scale))
    k = 0
    while k < len(bands):
        start = k
        top, seed = bands[k]
        k += 1
        if len(seed)<2 or any(len(s)>64 for _,s in seed):
            continue
        while (k < len(bands) and bands[k][0]-bands[k-1][0] < 3.3*scale
               and _aligned(seed,bands[k][1],scale)):
            k += 1
        if k-start < 2:
            continue
        # A centered heading may align differently from the data.
        if start and top-bands[start-1][0] <= 2.5*scale:
            header = bands[start-1][1]
            if len(header)==len(seed) and all(
                abs((h.x0+h.x1)-(c.x0+c.x1)) < max(5*scale,c.width+h.width)
                for (h,_),(c,_) in zip(header,seed)):
                start -= 1
        if k-start < 3:
            continue
        rows = [row for _,row in bands[start:k]]
        grid = [[s for _,s in row] for row in rows]
        if not _credible(grid):
            continue
        count = len(seed)
        if count==2 and all(row[0]==row[1] for row in grid):
            # Identical tick sequences on the vertical axes of adjacent plots.
            continue
        if count==2 and all(re.fullmatch(r'\d+\s*[:：]', row[0]) for row in grid):
            # Line numbers in a pseudocode listing are not a data column.
            continue
        if any(all(re.search(r'\S+@\S+\.\S+', val) for val in row) for row in grid):
            # Author names alternating with centered rows of e-mail addresses.
            continue
        # A broad gutter between columns of prose is not a table.
        if median(len(s) for row in grid for s in row)>20:
            continue
        if sum(len(s)>32 for row in grid for s in row) > len(rows)*.5:
            continue
        numeric = sum(bool(_NUMBER.fullmatch(s)) for row in grid[1:] for s in row)
        if count==2 and not relaxed and numeric<len(rows)-1:
            continue
        if not relaxed and numeric==0 and (len(rows)<4 or count<3):
            continue
        if all(_NUMBER.fullmatch(s) for row in grid for s in row) and not relaxed:
            continue
        pitches=[bands[i][0]-bands[i-1][0] for i in range(start+1,k)]
        if max(pitches)>median(pitches)*1.8:
            continue
        box=pdf.Rect(rows[0][0][0])
        for row in rows:
            for r,_ in row:
                box |= r
        if start and bands[start][0]-bands[start-1][0]<=2.1*scale:
            top_row = bands[start-1][1]
            grouped = _header_groups(top_row, rows[0], scale)
            if grouped:
                grid.insert(0, grouped)
                for r,_ in top_row:
                    box |= r
        if any(_overlap(box,fig)>.3 for fig in figures):
            continue
        yield box, 'table', grid


def detect_tables(p, strategy='lines', figures=()):
    """Return disjoint (Rect, 'table', grid) candidates in page coordinates."""
    figures = tuple(pdf.Rect(r) for r in figures)
    words = p.get_text('words')
    if len(words)<4:
        return []
    candidates = []
    rules=list(_rules(p))
    boxes = list(_vector_boxes(p,figures,rules))
    for clip in boxes:
        if any(_overlap(clip,r)>.5 for r in figures):
            continue
        try:
            # Restrict the line finder to the local grid. On full pages, chart
            # ticks elsewhere can otherwise snap to an unrelated column edge.
            found=p.find_tables(clip=clip,use_layout=False,snap_tolerance=1.2,join_tolerance=2)
            for tab in getattr(found, 'tables', ()):
                if tab.row_count<2 or tab.col_count<2:
                    continue
                grid = _ruled_grid(tab)
                if _credible(grid):
                    candidates.append((pdf.Rect(tab.bbox),'table',grid))
        except (RuntimeError,ValueError,IndexError):
            # Malformed vector data should not prevent text-only extraction.
            continue
        if not any(_overlap(clip,r)>.7 for r,_,_ in candidates):
            local=[w for w in words if ((w[0]+w[2])*.5,(w[1]+w[3])*.5) in clip]
            sparse=_sparse_grid(clip,local,rules)
            if sparse:
                candidates.append(sparse)
    relaxed = strategy=='text'
    # Use the same borderless routine for unruled tables and "booktabs" grids.
    free = [w for w in words if not any(((w[0]+w[2])*.5,(w[1]+w[3])*.5) in r
                                       for r in figures)]
    candidates.extend(_text_candidates(free,figures,relaxed))
    # A compact table may occupy one column while the facing column contains
    # continuous prose. Reuse the current page's inferred gutter if available.
    split = getattr(getattr(p, '_pf_layout', None), 'split', None)
    if split:
        for col in ([w for w in free if w[2]<split], [w for w in free if w[0]>split]):
            candidates.extend(_text_candidates(col,figures,relaxed))
    for box in boxes:
        if any(_overlap(box,r)>.7 for r,_,_ in candidates):
            continue
        local = [w for w in free if ((w[0]+w[2])*.5,(w[1]+w[3])*.5) in box]
        candidates.extend(_text_candidates(local,figures,True))
    result=[]
    for item in candidates:
        if not any(_overlap(item[0],r)>.4 for r,_,_ in result):
            result.append(item)
    return sorted(result,key=lambda t:(t[0].y0,t[0].x0))
