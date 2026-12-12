"""Safe source-object editing in unrotated PDF coordinates."""
import base64
import io
import unittest

from PIL import Image
import pymupdf as pdf

from pdf_native import extract, remove


def picture(alpha=False):
    buf = io.BytesIO()
    image = Image.new('RGBA' if alpha else 'RGB', (240, 120),
                      (80, 130, 190, 130) if alpha else (30, 140, 180))
    image.save(buf, format='PNG' if alpha else 'JPEG')
    return buf.getvalue()


class NativeEditingTests(unittest.TestCase):
    def setUp(self):
        self.doc = pdf.open()
        self.p = self.doc.new_page(width=440, height=610)
        self.addCleanup(self.doc.close)

    def test_text_geometry_style_and_independent_ids(self):
        p = self.p
        p.insert_text((14, 30), 'First', color=(1, 0, 0), fontsize=12, fontname='cobi')
        p.insert_text((16, 64), '中文测试', fontsize=12, fontname='china-s')
        p.insert_text((16, 100), 'First', fontsize=9, fontname='tiro')
        data = self.doc.tobytes()
        with pdf.open(stream=data, filetype='pdf') as source:
            a, b, c = extract(source[0])
            self.assertTrue(a['native'] and a['id'].startswith('native-'))
            self.assertAlmostEqual(a['x'],14)
            self.assertAlmostEqual(a['baseline'] + a['y'],30)
            self.assertEqual((a['color'], a['size'], a['font']), ('#ff0000',12,'mono'))
            self.assertTrue(a['bold'] and a['italic'])
            self.assertNotEqual(a['id'], c['id'])
            self.assertEqual(b['text'], '中文测试')
            self.assertEqual(c['font'], 'serif')
        with pdf.open(stream=data, filetype='pdf') as doc:
            remove(doc[0], [b['id'], a['id']])
            self.assertEqual(doc[0].get_text().strip(), 'First')
            self.assertGreater(doc[0].search_for('First')[0].y0, 80)

    def test_remove_only_middle_of_tightly_spaced_lines(self):
        p = self.p
        p.draw_rect((10,10,400,180), fill=(1,.9,.4))
        for i, text in enumerate(['Keep above', 'Remove me', 'Keep below']):
            p.insert_text((35,50 + i*11), text, fontsize=11)
        colour = p.get_pixmap().pixel(25, 56)
        target = next(o for o in extract(p) if o['text']=='Remove me')
        remove(p, [target['id']])
        with pdf.open(stream=self.doc.tobytes(), filetype='pdf') as doc:
            self.assertEqual(doc[0].get_text().splitlines(), ['Keep above', 'Keep below'])
            self.assertEqual(doc[0].get_pixmap().pixel(59, 56), colour)
            self.assertEqual(len(doc[0].get_drawings()),1)

    def test_only_one_instance_of_shared_image(self):
        p = self.p
        xref = p.insert_image((20, 20, 160, 90), stream=picture())
        p.insert_image((220, 20, 360, 90), xref=xref)
        page2 = self.doc.new_page(width=440, height=610)
        page2.insert_image((220, 20, 360, 90), xref=xref)
        p = self.doc[0]
        a,b = extract(p)
        self.assertNotEqual(a['id'],b['id'])
        self.assertTrue(b['image'].startswith('data:image/jpeg;base64,'))
        before = page2.get_pixmap().samples
        remove(p,[a['id']])
        with pdf.open(stream=self.doc.tobytes(garbage=4), filetype='pdf') as doc:
            images = doc[0].get_image_info()
            self.assertEqual(len(images),1)
            self.assertAlmostEqual(images[0]['bbox'][0], 220)
            self.assertEqual(doc[1].get_pixmap().samples, before)

    def test_alpha_channel_and_image_size_preserved(self):
        p = self.p
        p.insert_image((20, 20, 160, 90), stream=picture(alpha=True))
        target = extract(p)[0]
        raw = base64.b64decode(target['image'].split(',')[1])
        with Image.open(io.BytesIO(raw)) as im:
            self.assertEqual(im.size, (240,120))
            self.assertEqual(im.mode, 'RGBA')
            self.assertEqual(im.getpixel((20, 20))[3],130)
        before = p.get_pixmap().pixel(60,55)
        remove(p,[target['id']])
        p.insert_image((200, 20, 340, 90), stream=raw)
        self.assertEqual(p.get_pixmap().pixel(240,55), before)

    def test_mixed_removal_keeps_underlying_text_and_image(self):
        p = self.p
        p.insert_image((20, 20, 160, 90), stream=picture())
        p.insert_image((220, 20, 360, 90), stream=picture(alpha=True))
        p.insert_text((34, 56), 'Keep this')
        p.insert_text((240, 56), 'Remove this')
        objects = extract(p)
        remove(p,[o['id'] for o in objects if
                  (o['type']=='image' and o['x']<200) or o.get('text')=='Remove this'])
        self.assertEqual(self.doc[0].get_text().strip(),'Keep this')
        self.assertEqual([im['bbox'][0] for im in self.doc[0].get_image_info()],[220.0])

    def test_skip_unsafe_targets(self):
        p = self.p
        p.insert_text((12, 32), 'Invisible', render_mode=3)
        p.insert_text((45, 205), 'Vertical', rotate=90)
        p.insert_image((50, 200, 190, 270), stream=picture())
        p.insert_image((80, 230, 220, 300), stream=picture())
        p.insert_image((44, 330, 114, 470), stream=picture(), rotate=90)
        self.assertEqual(extract(p), [])
        p.insert_text((80, 532), 'Visible')
        self.assertEqual(len(extract(p)),1)
        p.add_redact_annot((2,2,4,4))
        self.assertEqual(extract(p), [])
        self.assertEqual(len(list(p.annots())),1)

    def test_scan_page_not_exposed_as_movable_background(self):
        self.p.insert_image(self.p.rect, stream=picture(), keep_proportion=False)
        self.assertEqual(extract(self.p), [])

    def test_cropped_image_does_not_expose_pixels_outside_clip(self):
        self.p.insert_image((60,100,260,200),stream=picture())
        xref=self.p.get_contents()[0]
        stream=self.doc.xref_stream(xref)
        self.doc.update_stream(xref,b'q 60 440 80 30 re W n ' + stream + b' Q')
        self.assertEqual(extract(self.doc[0]), [])

    def test_use_pdf_orientation_even_if_jpeg_has_exif_rotation(self):
        bitmap=Image.new('RGB',(100,50),(16,76,144))
        meta=bitmap.getexif()
        meta[274]=6
        raw=io.BytesIO()
        bitmap.save(raw, format='JPEG', exif=meta)
        self.p.insert_image((20,60,220,160),stream=raw.getvalue())
        item=extract(self.p)[0]
        with Image.open(io.BytesIO(base64.b64decode(item['image'].split(',')[1]))) as image:
            self.assertEqual(image.size, (100,50))
            self.assertEqual(image.getexif().get(274, 1), 1)

    def test_protect_hyperlinks_and_validate_every_id_before_removing(self):
        self.p.insert_text((40, 44), 'Click here')
        self.p.insert_text((40, 80), 'Other line')
        self.p.insert_link({'kind':pdf.LINK_URI, 'uri':'https://example.org',
                            'from':pdf.Rect(35, 30, 125, 50)})
        with pdf.open(stream=self.doc.tobytes(), filetype='pdf') as doc:
            p=doc[0]
            (obj,)=extract(p)
            self.assertEqual(obj['text'], 'Other line')
            before=p.read_contents()
            with self.assertRaises(ValueError):
                remove(p,[obj['id'], 'native-invalid'])
            self.assertEqual(p.read_contents(), before)
            remove(p, [obj['id']])
            self.assertEqual(len(doc[0].get_links()),1)
            self.assertEqual(doc[0].get_text().strip(), 'Click here')


if __name__ == '__main__':
    unittest.main()
