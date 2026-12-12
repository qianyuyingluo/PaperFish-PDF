"""Local PDF editor. Each edited page owns a removable, self-contained form.

All geometry uses points on the displayed, top-left oriented page. The editing
record is reachable only from the form's paint instruction. It never contains
a copy of the original PDF or of any removed objects. Pictures are stored once
as PDF images and looked up by local resource name when reopening.
"""
import base64
from functools import lru_cache
import io
import json
import os
from pathlib import Path
import re

from PIL import Image, ImageOps
import pymupdf as pdf

from engine import need, InputError


_FONT_DIR = Path(os.getenv('WINDIR', 'C:/Windows')) / 'Fonts'
_FONTS = {
    'sans': ('msyh.ttc', 'msyhbd.ttc'),
    'serif': ('simsun.ttc', 'simsun.ttc'),
    'mono': ('consola.ttf', 'consolab.ttf'),
    'kai': ('simkai.ttf', 'simkai.ttf'),
    'symbols': ('seguisym.ttf', 'seguisym.ttf'),
    'math': ('cambria.ttc', 'cambria.ttc'),
}
_LAYER_KEY = 'PaperFishEditor'
_MAX_PIXELS = 48_000_000
_REF = re.compile(r'(\d+) 0 R')
_DRAW = re.compile(rb'\s*q\s+/(fzFrm\d+)\s+Do\s+Q\s*')


def _number(n, low=-1000000, high=1000000):
    need(isinstance(n, (int, float)) and low <= n <= high, '编辑对象的坐标或尺寸无效。')
    return n


def _clean(obj):
    """Validate both uploaded and restored objects before passing to either renderer."""
    need(isinstance(obj, dict), '编辑对象无效。')
    key = obj.get('id')
    kind = obj.get('type')
    need(isinstance(key, str) and 0 < len(key) < 512, '编辑对象编号无效。')
    need(kind in ('text', 'image', 'pen', 'line'), '无法识别编辑对象。')
    out = dict(id=key, type=kind, x=_number(obj['x']), y=_number(obj['y']),
               w=_number(obj['w'], 0), h=_number(obj['h'], 0))
    if kind == 'image':
        need(out['w'] > 0 and out['h'] > 0, '图片尺寸无效。')
        out.update(locked=bool(obj.get('locked', True)), image=obj['image'])
        return out
    color = obj.get('color', '#142938')
    need(isinstance(color, str) and re.fullmatch(r'#[a-fA-F0-9]{6}', color), '颜色无效。')
    out['color'] = color
    if kind == 'text':
        text = obj.get('text', '')
        need(isinstance(text, str) and len(text) <= 200000, '单个文本框内容过长。')
        lines = obj.get('lines') or text.split('\n')
        need(isinstance(lines, list) and len(lines) <= 10000 and
             all(isinstance(ln, str) and '\n' not in ln and '\r' not in ln for ln in lines),
             '文本换行数据无效。')
        # The editable string and displayed text must represent the same content.
        if ''.join(text.split()) != ''.join(''.join(lines).split()):
            lines = text.split('\n')
        font = obj.get('font', 'sans')
        align = obj.get('align', 'left')
        size = _number(obj.get('size', 14), .1, 5000)
        lh = _number(obj.get('lineHeight', 1.35), .1, 20)
        out.update(text=text, lines=lines, size=size, color=color,
                   align=align if align in ('left', 'center', 'right') else 'left',
                   font=font if font in ('sans', 'serif', 'mono', 'kai') else 'sans',
                   italic=bool(obj.get('italic')), bold=bool(obj.get('bold')),
                   underline=bool(obj.get('underline')), lineHeight=lh,
                   baseline=_number(obj.get('baseline', size*(.88+(lh-1)/2))))
        widths = obj.get('widths')
        if isinstance(widths, list) and len(widths) == len(lines):
            out['widths'] = [_number(width, 0) for width in widths]
    else:
        pts = obj.get('points')
        need(isinstance(pts, list) and 1 <= len(pts) <= 300000, '线条坐标无效。')
        out.update(stroke=_number(obj.get('stroke', 2), .01, 1000),
                   points=[[_number(x), _number(y)] for x, y in pts])
    return out


@lru_cache(maxsize=12)
def _font(family, bold):
    path = _FONT_DIR / _FONTS[family][int(bold)]
    if not path.exists():
        return None
    synth = bold and _FONTS[family][0] == _FONTS[family][1]
    return pdf.Font(fontfile=str(path)), 'PF' + path.stem, str(path), synth


def _runs(line, family, bold):
    """Leave mixed CJK/Latin text selectable, including Chinese in a Latin monospace font."""
    fonts = list(dict.fromkeys((family, 'sans', 'serif', 'symbols', 'math')))
    previous = None
    run = []
    for ch in line.replace('\t', '    '):
        for name in fonts:
            font = _font(name, bold)
            if font and font[0].has_glyph(ord(ch)):
                break
        else:
            raise InputError('本机字体不支持字符「'+ch+'」，请更换文字或使用图片。')
        if previous and previous != font:
            yield previous, ''.join(run)
            run.clear()
        previous = font
        run.append(ch)
    if run:
        yield previous, ''.join(run)


def _text(page, obj, rgb, glyphs):
    size = obj['size']
    y = obj['y'] + obj['baseline']
    ratio = {'left': 0, 'center': .5, 'right': 1}[obj['align']]
    for i, line in enumerate(obj['lines']):
        if line.strip():
            runs = list(_runs(line, obj['font'], obj['bold']))
            lengths = [f[0].text_length(s, fontsize=size) for f, s in runs]
            natural = sum(lengths)
            width = obj['widths'][i] if 'widths' in obj else natural
            scale = width / natural if natural and width else 1
            x = obj['x'] + (obj['w'] - natural*scale)*ratio
            left = x
            for ((font, name, path, synth), s), advance in zip(runs, lengths):
                pt = pdf.Point(x, y)
                transform = pdf.Matrix(scale, 0, .2 if obj['italic'] else 0, 1, 0, 0)
                page.insert_text(pt, s, fontsize=size, fontname=name, fontfile=path,
                                 color=rgb, render_mode=2 if synth else 0, border_width=.028,
                                 morph=(pt, transform))
                # Some Windows fonts share glyphs for e.g. space and NBSP.
                # Use the input characters, not the font's reverse-map defaults.
                table = glyphs.setdefault(name, {})
                for char in set(s):
                    gid = font.has_glyph(ord(char))
                    table[gid] = min(char, table.get(gid, char))
                x += advance * scale
            if obj['underline']:
                baseline = y + size*.095
                page.draw_line((left, baseline), (x, baseline), color=rgb, width=size*.054)
        y += size * obj['lineHeight']


def _unicode_maps(layers, glyphs):
    """Keep copy/paste exact for embedded subsets including mixed Chinese and Latin text."""
    seen = set()
    for layer in layers:
        for entry in layer.get_fonts():
            ref, name = entry[0], entry[4]
            if name not in glyphs or ref in seen or entry[5] != 'Identity-H':
                continue
            seen.add(ref)
            target = _reference(layers, ref, 'ToUnicode')
            if not target:
                continue
            items = [f'<{gid:04x}> <{ch.encode("utf-16-be").hex()}>'
                     for gid, ch in sorted(glyphs[name].items())]
            lines = ['/CIDInit /ProcSet findresource begin', '12 dict begin', 'begincmap',
                     '/CIDSystemInfo <</Registry(Adobe)/Ordering(UCS)/Supplement 0>> def',
                     '/CMapName /Adobe-Identity-UCS def', '/CMapType 2 def',
                     '1 begincodespacerange', '<0000> <FFFF>', 'endcodespacerange']
            for i in range(0, len(items), 100):
                part = items[i:i+100]
                lines.extend([f'{len(part)} beginbfchar', *part, 'endbfchar'])
            lines.extend(['endcmap', 'CMapName currentdict /CMap defineresource pop', 'end', 'end'])
            layers.update_stream(target, '\n'.join(lines).encode('ascii'))


def _image_data(uri):
    try:
        prefix, encoded = uri.split(',', 1)
        need(prefix.lower() in ('data:image/png;base64', 'data:image/jpeg;base64',
             'data:image/jpg;base64', 'data:image/webp;base64', 'data:image/bmp;base64'),
             '请使用 JPG、PNG、WebP 或 BMP 图片。')
        data = base64.b64decode(encoded, validate=True)
        with Image.open(io.BytesIO(data)) as src:
            need(src.width * src.height <= _MAX_PIXELS, '图片过大，请先压缩到 4800 万像素以内。')
            if src.format in ('JPEG', 'PNG') and src.getexif().get(274, 1) == 1:
                src.load()
                return data
            out = io.BytesIO()
            ImageOps.exif_transpose(src).convert('RGBA').save(out, 'PNG')
            return out.getvalue()
    except InputError:
        raise
    except Exception as ex:
        raise InputError('这张图片无法读取，请重新选择。') from ex


def _paint(page, obj, glyphs):
    if obj['type'] == 'image':
        x, y = obj['x'], obj['y']
        r = pdf.Rect(x, y, x+obj['w'], y+obj['h'])
        image_xref = page.insert_image(r, stream=_image_data(obj.pop('image')), keep_proportion=False)
        obj['resource'] = next(entry[7] for entry in page.get_images() if entry[0] == image_xref)
        return
    rgb = tuple(v/255 for v in bytes.fromhex(obj['color'][1:]))
    if obj['type'] == 'text':
        _text(page, obj, rgb, glyphs)
    else:
        pts = obj['points']
        if len(pts) == 1 or all(p == pts[0] for p in pts):
            page.draw_circle(pts[0], obj['stroke']/2, color=None, fill=rgb)
        else:
            page.draw_polyline(pts, width=obj['stroke'], color=rgb, lineCap=1, lineJoin=1)


def _reference(doc, xref, key):
    kind, raw = doc.xref_get_key(xref, key)
    if kind == 'xref' and (match := _REF.fullmatch(raw)):
        return int(match.group(1))
    return 0


def _dictionary(doc, xref, key):
    """Make nested resource dictionaries private before editing shared inherited resources."""
    kind, value = doc.xref_get_key(xref, key)
    if kind == 'xref':
        return doc.xref_object(int(value.split()[0]))
    return value if kind == 'dict' else '<<>>'


def _private_resources(page):
    doc = page.parent
    current = page.xref
    visited = set()
    while current not in visited and doc.xref_get_key(current, 'Resources')[0] == 'null':
        visited.add(current)
        parent = _reference(doc, current, 'Parent')
        if not parent:
            break
        current = parent
    doc.xref_set_key(page.xref, 'Resources', _dictionary(doc, current, 'Resources'))
    doc.xref_set_key(page.xref, 'Resources/XObject', _dictionary(doc, page.xref, 'Resources/XObject'))


def _read_image(doc, form, name):
    if not isinstance(name, str) or not re.fullmatch('fzImg[0-9]+', name):
        raise ValueError('invalid image resource')
    xref = _reference(doc, form, 'Resources/XObject/'+name)
    if not xref:
        raise ValueError('missing image')
    data = doc.extract_image(xref)
    if not data or data['width']*data['height'] > _MAX_PIXELS:
        raise ValueError('invalid image')
    if data['smask']:
        pix = pdf.Pixmap(doc, xref)
        if pix.alpha:
            pix = pdf.Pixmap(pix, 0)
        pix = pdf.Pixmap(pix, pdf.Pixmap(doc, data['smask']))
        image = pix.tobytes('png')
        mime = 'png'
    elif data['ext'] in ('png', 'jpeg'):
        image, mime = data['image'], data['ext']
    else:
        image = pdf.Pixmap(doc, xref).tobytes('png')
        mime = 'png'
    return 'data:image/'+mime+';base64,'+base64.b64encode(image).decode('ascii')


def _frame(page):
    return [page.rotation, *[round(n, 3) for n in page.cropbox]]


def _detach(page):
    """Detach only our own paint stream and companion form from this in-memory page."""
    doc = page.parent
    contents = page.get_contents()
    for paint in reversed(contents):
        record = _reference(doc, paint, _LAYER_KEY)
        if not record:
            continue
        try:
            match = _DRAW.fullmatch(doc.xref_stream(paint))
            if not match:
                continue
            data = json.loads(doc.xref_stream(record))
            if data['version'] != 1 or data['frame'] != _frame(page):
                continue
            key = 'Resources/XObject/'+match.group(1).decode('ascii')
            wrapper = _reference(doc, page.xref, key)
            inner = _reference(doc, wrapper, 'Resources/XObject/fullpage') if wrapper else 0
            if not inner:
                continue
            objects = []
            for obj in data['objects']:
                if obj.get('type') == 'image':
                    obj['image'] = _read_image(doc, inner, obj['resource'])
                objects.append(_clean(obj))
        except (TypeError, ValueError, RuntimeError, KeyError, AttributeError, RecursionError):
            # A third-party edit may have flattened or replaced part of the layer.
            # In that case leave all visible content in the background.
            continue
        _private_resources(page)
        doc.xref_set_key(page.xref, 'Contents', '['+' '.join(f'{x} 0 R' for x in contents if x != paint)+']')
        doc.xref_set_key(page.xref, key, 'null')
        return objects
    return []


def _orient(page):
    if not page.rotation:
        return
    # PyMuPDF remove_rotation resets the crop box, so transform and restore it.
    old_crop = page.cropbox
    media = page.mediabox
    page.set_cropbox(pdf.Rect(media.x0, 0, media.x1, media.height))
    crop = old_crop * page.rotation_matrix
    page.remove_rotation()
    page.set_cropbox(crop)


def _remove(page, ids):
    if not ids:
        return
    from pdf_native import remove
    try:
        remove(page, ids)
    except ValueError as ex:
        raise InputError(str(ex)) from ex


def prepare_preview(page, remove=()):
    objects = _detach(page)
    _orient(page)
    if remove:
        _remove(page, remove)
        return {}
    try:
        from pdf_native import extract
        native = extract(page)
    except Exception:
        # Exotic encodings and unsupported graphical primitives stay in the PDF.
        native = []
    return {'objects':objects, 'native':native}


def _attach(page, layers, index, objects):
    doc = page.parent
    _private_resources(page)
    page.show_pdf_page(page.rect, layers, index, keep_proportion=False)
    paint = page.get_contents()[-1]
    need(_DRAW.fullmatch(doc.xref_stream(paint)), '页面图层生成失败，请重试。')
    xref = doc.get_new_xref()
    doc.update_object(xref, '<<>>')
    info = dict(version=1, frame=_frame(page), objects=objects)
    doc.update_stream(xref, json.dumps(info, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode())
    doc.xref_set_key(paint, _LAYER_KEY, f'{xref} 0 R')


def edit_document(doc, editor):
    need(isinstance(editor, dict) and editor.get('version') == 1, '编辑数据版本不兼容，请刷新后重新打开。')
    changed = editor.get('pages')
    need(isinstance(changed, list) and changed, '请先在预览中编辑内容。')
    staged = {}
    glyphs = {}
    seen = set()
    with pdf.open() as layers:
        for state in changed:
            idx = state['page']
            need(isinstance(idx, int) and 0 <= idx < len(doc) and idx not in seen, '编辑页码无效。')
            seen.add(idx)
            page = doc[idx]
            _detach(page)
            _orient(page)
            _remove(page, state.get('remove'))
            objects = [_clean(obj) for obj in state['objects']]
            if not objects:
                continue
            layer = layers.new_page(width=page.rect.width, height=page.rect.height)
            for obj in objects:
                _paint(layer, obj, glyphs)
            if layer.get_contents():
                staged[idx] = (layer.number, objects)
        if staged:
            # Only subset fonts we just embedded. Never rewrite fonts in the user's pages.
            layers.subset_fonts()
            _unicode_maps(layers, glyphs)
            for idx, (index, objects) in staged.items():
                _attach(doc[idx], layers, index, objects)


def forget_edits(page):
    """Do not let the editor restore text or pictures after a destructive redaction."""
    doc = page.parent
    for xref in page.get_contents():
        if _reference(doc, xref, _LAYER_KEY):
            doc.xref_set_key(xref, _LAYER_KEY, 'null')
