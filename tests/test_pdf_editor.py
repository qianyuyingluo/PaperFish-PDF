"""Round-trip tests for editable PaperFish pages. No input files are required."""
import base64
from io import BytesIO
import unittest

from PIL import Image
import pymupdf as pdf

from engine import InputError, convert, preview, read_pdf, save


def picture(fmt='PNG'):
    buf = BytesIO()
    img = Image.new('RGBA', (320, 192), (58, 176, 120, 140))
    (img.convert('RGB') if fmt == 'JPEG' else img).save(buf, fmt)
    return 'data:image/'+fmt.lower()+';base64,'+base64.b64encode(buf.getvalue()).decode()


def page(raw, index=0, **kwargs):
    opts = {'edit':True, 'from':index, 'edge':600, **kwargs}
    return preview(raw, opts)['pages'][0]


def export(src, objects, **kwargs):
    state = dict(page=0, objects=objects, **kwargs)
    return convert('edit', [src], {'editor':{'version':1, 'pages':[state]}})[0]


class EditorTests(unittest.TestCase):
    def setUp(self):
        with pdf.open() as d:
            for i in range(3):
                p = d.new_page(width=460, height=600)
                p.insert_text((30, 100), f'Original page {i+1}')
            self.src = save(d)
        self.label = dict(id='t', type='text', x=40, y=140, w=250, h=60,
                          size=19, color='#0f7570', bold=True, italic=True, underline=True,
                          text='科学与工程 12.0\n研究方向 Ω', font='sans', lineHeight=1.35)
        self.pic = dict(id='i', type='image', x=50, y=210, w=150, h=90, image=picture())
        self.pen = dict(id='p', type='pen', x=15, y=410, w=100, h=90,
                        points=[[15,410], [56,433], [99,500], [115,488]])
        self.line = dict(id='l', type='line', x=30, y=390, w=140, h=0,
                         points=[[30,390], [170,390]], stroke=2)

    def test_reopen_edit_and_delete(self):
        out = export(self.src, [self.label, self.pic, self.pen, self.line])
        with read_pdf(out) as d:
            p = d[0]
            self.assertIn('科学与工程 12.0', p.get_text())
            self.assertIn('研究方向 Ω', p.get_text())
            self.assertIn('Original page 1', p.get_text())
            self.assertEqual(len(p.get_images()), 1)
            self.assertEqual(p.get_images()[0][2:4], (320, 192))
            self.assertTrue(p.get_images()[0][1])
            self.assertEqual(len(p.get_drawings()), 4)
        original = page(self.src)
        restored = page(out)
        self.assertNotIn('objects', page(out, edit=False))
        self.assertNotIn('native', page(out, edit=False))
        self.assertEqual(restored['img'], original['img'])
        self.assertEqual(restored['native'], original['native'])
        self.assertEqual([obj['id'] for obj in restored['objects']], ['t', 'i', 'p', 'l'])
        self.assertEqual(restored['objects'][0]['text'], self.label['text'])
        self.assertTrue(restored['objects'][0]['underline'])
        picture2 = dict(restored['objects'][1], x=230, w=60, h=125, locked=False)
        changed = export(out, [picture2])
        self.assertFalse(page(changed)['objects'][0]['locked'])
        with read_pdf(changed) as d:
            self.assertEqual(len(d[0].get_images()), 1)
            for actual, expected in zip(d[0].get_image_info()[0]['bbox'], (230,210,290,335)):
                self.assertAlmostEqual(actual, expected, delta=.01)
            self.assertNotIn('研究方向', d[0].get_text())
            self.assertFalse(d[0].get_drawings())
        clear = export(changed, [])
        with read_pdf(clear) as d:
            self.assertFalse(d[0].get_images())
            self.assertFalse(d[0].get_xobjects())
        self.assertEqual(page(clear)['objects'], [])
        self.assertEqual(page(clear)['img'], original['img'])

    def test_alignment_and_widths(self):
        obj = dict(self.label, text='试验 Test', align='right', widths=[140],
                   size=15, baseline=15, italic=False, underline=False)
        data = export(self.src, [obj])
        with read_pdf(data) as d:
            spans = d[0].get_text('dict')['blocks'][1]['lines'][0]['spans']
            self.assertEqual(''.join(s['text'] for s in spans), '试验 Test')
            self.assertAlmostEqual(spans[0]['origin'][0], 150, delta=.05)
            self.assertAlmostEqual(spans[0]['origin'][1], 155, delta=.05)
            self.assertAlmostEqual(spans[-1]['bbox'][2], 290, delta=.5)

    def test_fonts_mixed_scripts(self):
        value = '微纳光学 123 abc β ±'
        for family in ('sans','serif','kai','mono'):
            with self.subTest(family=family):
                obj = dict(self.label, text=value, font=family, italic=False)
                with read_pdf(export(self.src, [obj])) as doc:
                    self.assertIn(value, doc[0].get_text())

    def test_native_removal_has_same_background_after_export(self):
        out = export(self.src, [self.pic])
        current = page(out)
        ident = current['native'][0]['id']
        self.assertEqual(current['native'][0]['text'], 'Original page 1')
        clean = page(out, remove=[ident])
        self.assertNotIn('native', clean)
        self.assertNotIn('objects', clean)
        updated = export(out, [self.label], remove=[ident])
        self.assertEqual(clean['img'], page(updated)['img'])
        with read_pdf(updated) as result:
            self.assertNotIn('Original page 1', result[0].get_text())
            self.assertIn('研究方向', result[0].get_text())
            self.assertIn('Original page 2', result[1].get_text())
        with self.assertRaises(InputError):
            export(out, [self.label], remove=['unknown'])

    def test_multipage_reused_image(self):
        states = [dict(page=i, objects=[dict(self.pic, image=picture('JPEG')),
                       dict(self.label, text=f'第 {i} 页')]) for i in range(2)]
        raw = convert('edit', [self.src], {'editor':dict(version=1, pages=states)})[0]
        self.assertEqual(page(raw,1)['objects'][1]['text'], '第 1 页')
        self.assertFalse(page(raw,2)['objects'])
        edited = export(raw, [])
        self.assertEqual(page(edited,1)['objects'], page(raw,1)['objects'])
        self.assertTrue(page(raw)['objects'][0]['image'].startswith('data:image/jpeg;'))
        with read_pdf(edited) as d:
            self.assertFalse(d[0].get_images())
            self.assertEqual(len(d[1].get_images()), 1)
            self.assertEqual(d[2].get_text(), 'Original page 3\n')

    def test_rotated_cropped_pages(self):
        for angle in (0, 90, 180, 270):
            with self.subTest(angle=angle):
                with read_pdf(self.src) as src:
                    src[0].set_cropbox((10,20,430,575))
                    src[0].set_rotation(angle)
                    original = save(src)
                    rect = src[0].rect
                    digest = src[0].get_pixmap().digest
                out = export(original, [self.pic, self.line])
                with read_pdf(out) as d:
                    self.assertEqual(d[0].rect, rect)
                    self.assertEqual(d[0].get_image_info()[0]['bbox'], (50,210,200,300))
                with read_pdf(export(out, [])) as d:
                    self.assertEqual(d[0].get_pixmap().digest, digest)

    def test_editor_data_does_not_survive_redaction(self):
        edited = export(self.src, [self.label, self.pic])
        result = convert('redact', [edited], {'marks':[dict(page=0, rect=[.02,.2,.8,.60])]})[0]
        self.assertFalse(page(result)['objects'])
        with read_pdf(result) as d:
            self.assertNotIn('研究方向', d[0].get_text())
            self.assertFalse(d[0].get_images())
            for xref in range(1, d.xref_length()):
                self.assertNotIn('PaperFishEditor', d.xref_object(xref))
                if d.xref_is_stream(xref):
                    self.assertNotIn('研究方向'.encode(), d.xref_stream(xref))

    def test_legacy_overlay_and_signature(self):
        for mode in ('edit','sign'):
            out = convert(mode, [self.src], {'marks':[dict(page=0, image=picture())]})[0]
            with read_pdf(out) as d:
                self.assertEqual(len(d[0].get_images()), 1)
                self.assertIn('Original page 1', d[0].get_text())

    def test_invalid_editor_input(self):
        for obj in [dict(self.pic, image='data:image/png;base64,invalid'),
                    dict(self.label, size=float('nan')), dict(self.line, points=[])]:
            with self.assertRaises(InputError):
                export(self.src, [obj])


if __name__ == '__main__':
    unittest.main()
