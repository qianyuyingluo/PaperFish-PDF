"""Discover and remove isolated objects in the original PDF page.

Call on an unrotated page with the editor's own content streams detached.
Unmodified objects stay in their original PDF representation. This module
never replaces the page with an image or deletes a shared image by xref.
"""
import base64
from collections import Counter
from hashlib import blake2s
import io
import math
import re
import unicodedata

from PIL import Image
import pymupdf as pdf


_TEXT_FLAGS = pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES
_MAX_ENCODED = 20 * 1024 * 1024
_ERROR = '无法安全地分离这处原文或图片，请撤销此次改动。'


def _key(page, kind, position, rect, value):
    # Stable across preview/export, independent of dynamic PDF stream numbers.
    ident = (page.number, kind, position, tuple(round(v, 3) for v in rect), value)
    digest = blake2s(repr(ident).encode('utf8'), digest_size=10).hexdigest()
    return 'native-' + digest


def _box(rect):
    return dict(x=rect.x0, y=rect.y0, w=rect.width, h=rect.height)


def _lines(page):
    data = page.get_text('dict', flags=_TEXT_FLAGS)
    return [line for block in data['blocks'] for line in block.get('lines', [])]


def _font(span):
    name = span['font'].lower()
    if 'kai' in name or '楷' in name:
        return 'kai'
    if span['flags'] & 8 or re.search(r'mono|courier|consolas', name):
        return 'mono'
    if span['flags'] & 4 or re.search(r'song|simsun|serif|times|宋|明体', name):
        return 'serif'
    return 'sans'


def _text_object(page, number, line, rect):
    if line['wmode'] or line['dir'][0] < .99999 or abs(line['dir'][1]) > .001:
        return
    spans = [s for s in line['spans'] if s['text'].strip()]
    if not spans:
        return
    style = max(spans, key=lambda s: len(s['text']))
    size = style['size']
    baseline = style['origin'][1]
    if not (3 <= size <= 512 and rect.height <= size * 2.1 and
            rect.y0 < baseline <= rect.y1 and rect.width > .5):
        return
    # A single editor line cannot faithfully represent layered glyphs,
    # invisible OCR, raised indices, changing colours or mixed emphasis.
    for span in spans:
        if (span.get('alpha', 255) != 255 or not span.get('char_flags', 16) & 48
                or span.get('bidi', 0) % 2 or span['color'] != style['color']
                or abs(span['size']-size) > .15 or abs(span['origin'][1]-baseline) > .35
                or (span['flags'] ^ style['flags']) & 18):
            return
    text = ''.join(s['text'] for s in line['spans'])
    if (len(text) > 3000 or '\ufffd' in text or
            any(unicodedata.category(c) in ('Cc', 'Co', 'Cs') for c in text)):
        return
    item = dict(id=_key(page, 'text', number, rect, text), type='text', native=True,
                text=text, lines=[text], size=size, color='#%06x' % (style['color'] & 0xffffff),
                font=_font(style), bold=bool(style['flags'] & 16), italic=bool(style['flags'] & 2),
                baseline=baseline-rect.y0, ascent=baseline-rect.y0, lineHeight=1.2,
                align='left', **_box(rect))
    # A thin strip through character centres avoids deleting adjacent lines
    # whose bounding boxes overlap at the ascenders and descenders.
    cy = baseline - .32 * size
    if not rect.y0 < cy < rect.y1:
        return
    inset = min(.12, rect.width*.1)
    return item, pdf.Rect(rect.x0+inset, cy-.075, rect.x1-inset, cy+.075)


def _image_bytes(block):
    raw, ext = block['image'], block['ext'].lower()
    mask = block.get('mask')
    if not mask and ext in ('png', 'jpeg', 'jpg') and block['colorspace'] in (1,3):
        # PDF already encodes orientation in its placement matrix. If the
        # bitmap also carries EXIF rotation, browsers would apply it twice.
        with Image.open(io.BytesIO(raw)) as src:
            if src.getexif().get(274, 1) == 1:
                return ('png' if ext == 'png' else 'jpeg'), raw
    pix = pdf.Pixmap(raw)
    if not pix.colorspace:
        raise ValueError(_ERROR)
    if pix.colorspace.n != 3:
        pix = pdf.Pixmap(pdf.csRGB, pix)
    if mask:
        if pix.alpha:
            pix = pdf.Pixmap(pix, 0)
        pix = pdf.Pixmap(pix, pdf.Pixmap(mask))
    return 'png', pix.tobytes('png')


def _can_move_image(page, info):
    rect = pdf.Rect(info['bbox'])
    a,b,c,d,x,y = info['transform']
    return (rect in page.rect and min(rect.width, rect.height) >= 6 and
            rect.get_area() < page.rect.get_area() * .85 and
            min(info['width'], info['height']) >= 2 and
            info['width'] * info['height'] <= 24000000 and
            a > 0 and d > 0 and abs(b) < .001 and abs(c) < .001 and
            # The text extractor can return clipped bounds but a full bitmap.
            # Do not reveal discarded pixels or stretch that image into the clip.
            max(abs(x-rect.x0), abs(y-rect.y0), abs(a-rect.width), abs(d-rect.height)) < .1 and
            info.get('colorspace', 0) in (1,3,4))


def _images(page, protected):
    # Get candidate bounds before asking MuPDF to decode any large scan.
    info = page.get_image_info()
    if not any(_can_move_image(page, x) for x in info):
        return
    if len(info) > 800 or sum(x['width']*x['height'] for x in info) > 50000000:
        return
    boxes = [pdf.Rect(x['bbox']) for x in info]
    budget = _MAX_ENCODED
    for block in page.get_text('dict')['blocks']:
        if block['type'] != 1 or not _can_move_image(page, block):
            continue
        rect = pdf.Rect(block['bbox'])
        # Overlaid / tiled masks and opaque page backgrounds need a true PDF
        # graphics editor. Never delete all instances of a reused resource.
        if (sum(rect.intersects(r) for r in boxes) != 1 or
                any(rect.intersects(r) for r in protected)):
            continue
        try:
            mime, raw = _image_bytes(block)
        except (ValueError, RuntimeError, TypeError, OSError, Image.DecompressionBombError):
            continue
        if len(raw) > budget:
            continue
        budget -= len(raw)
        digest = blake2s(raw, digest_size=10).hexdigest()
        key = _key(page, 'image', block['number'], rect, digest)
        item = dict(id=key, type='image', native=True, **_box(rect),
                    image=f'data:image/{mime};base64,'+base64.b64encode(raw).decode('ascii'))
        x,y = (rect.tl + rect.br) * .5
        yield item, pdf.Rect(x-.5,y-.5,x+.5,y+.5)


def _objects(page):
    if page.rotation:
        return
    # Applying redactions also consumes any outstanding redact annotations.
    # Leave these pages untouched and protect links, widgets and markup.
    protected = []
    for annot in page.annots():
        if annot.type[0] == pdf.PDF_ANNOT_REDACT:
            return
        protected.append(annot.rect)
    protected.extend(w.rect for w in page.widgets())
    protected.extend(pdf.Rect(link['from']) for link in page.get_links())
    yield from _images(page, protected)
    lines = _lines(page)
    if len(lines) > 1500:
        return
    boxes = [pdf.Rect(line['bbox']) for line in lines]
    for i, (line,rect) in enumerate(zip(lines, boxes)):
        if rect not in page.rect or rect.is_empty or not all(map(math.isfinite, rect)):
            continue
        if any(rect.intersects(r) for r in protected):
            continue
        row = _text_object(page, i, line, rect)
        if row is None:
            continue
        _, strip = row
        if any(strip.intersects(other) for j,other in enumerate(boxes) if i != j):
            continue
        yield row


def extract(page):
    """Return native objects as hit targets. The source page remains intact."""
    try:
        return [item for item,_ in _objects(page)]
    except (RuntimeError, ValueError, KeyError, TypeError, OverflowError):
        # A malformed source must not prevent adding new objects.
        return []


def _glyphs(text):
    return Counter(c for c in unicodedata.normalize('NFKC', text) if not c.isspace())


def _letters(page):
    return _glyphs(''.join(span['text'] for line in _lines(page) for span in line['spans']))


def _image_locations(page):
    return Counter(tuple(round(float(x),2) for x in image['bbox']) for image in page.get_image_info())


def remove(page, ids):
    """Remove only the selected occurrence, without a painted white patch.

    On failure the caller must discard its in-memory work document. Only
    server-computed regions are used. Never trust coordinates from the client.
    """
    if not ids:
        return
    if not isinstance(ids,(list,tuple,set,frozenset)) or not all(isinstance(i,str) for i in ids):
        raise ValueError(_ERROR)
    wanted = set(ids)
    objects = [(item,rect) for item,rect in _objects(page) if item['id'] in wanted]
    if len(objects) != len(wanted):
        raise ValueError(_ERROR)
    letters, locations = _letters(page), _image_locations(page)
    for item,_ in objects:
        if item['type'] == 'text':
            letters.subtract(_glyphs(item['text']))
        else:
            bbox = item['x'],item['y'],item['x']+item['w'],item['y']+item['h']
            locations[tuple(round(x,2) for x in bbox)] -= 1
    for kind in ('image','text'):
        areas = [area for item,area in objects if item['type'] == kind]
        if not areas:
            continue
        for rect in areas:
            page.add_redact_annot(rect, fill=False, cross_out=False)
        ok = page.apply_redactions(
            images=pdf.PDF_REDACT_IMAGE_REMOVE if kind=='image' else pdf.PDF_REDACT_IMAGE_NONE,
            graphics=pdf.PDF_REDACT_LINE_ART_NONE,
            text=pdf.PDF_REDACT_TEXT_REMOVE if kind=='text' else pdf.PDF_REDACT_TEXT_NONE)
        if not ok:
            raise ValueError(_ERROR)
    # get_image_info may cache the pre-edit geometry on the page wrapper.
    fresh = page.parent[page.number]
    if _letters(fresh) != letters or _image_locations(fresh) != locations:
        raise ValueError(_ERROR)
