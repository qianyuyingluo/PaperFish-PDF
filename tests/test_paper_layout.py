"""Synthetic layout tests, independent of any publication or filename.
Run from PaperFish with .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_paper_layout.py
"""
import io
import unittest

import pymupdf as pdf
from PIL import Image

from paper_layout import arrange, figures


class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.doc = pdf.open()
        self.page = self.doc.new_page(width=600, height=800)

    def tearDown(self):
        self.doc.close()

    def test_multicolumn_bands_and_object_identity(self):
        # The gutter lies left of centre. A full-width figure ends the first band.
        a = {'number': 9, 'code': 'x'}
        b = {'code': 'y'}
        items = [
            (pdf.Rect(35, 90, 251, 100), 'line', ['North west ', b]),
            (pdf.Rect(32, 165, 556, 330), 'image', b'graphic'),
            (pdf.Rect(275, 106, 556, 116), 'line', ['north east end.']),
            (pdf.Rect(40, 106, 251, 116), 'line', ['north west end.']),
            (pdf.Rect(275, 90, 556, 100), 'line', ['North east']),
            (pdf.Rect(275, 355, 556, 365), 'line', ['South east']),
            (pdf.Rect(40, 355, 251, 365), 'line', ['South west']),
            (pdf.Rect(55, 396, 212, 422), 'equation', [a]),
        ]
        result = arrange(items, self.page)
        contents = '|'.join(''.join(x for x in parts if isinstance(x,str))
                            if k == 'line' else k for _,k,parts in result)
        expected = ['North west', 'north west end.', 'North east', 'north east end.',
                    'image', 'South west', 'equation', 'South east']
        pos = [contents.index(word) for word in expected]
        self.assertEqual(pos,sorted(pos))
        self.assertIs(next(t[2][0] for t in result if t[1]=='equation'), a)
        self.assertIs(result[0][2][1], b)

    def test_wrap_and_preserve_hyphens(self):
        rows = [(pdf.Rect(40,i*11+60,525,i*11+70),'line',[s])
                for i,s in enumerate(('Check the interfero-', 'metric output for multi-', 'task applications.'))]
        self.assertEqual(arrange(rows,self.page)[0][2],['Check the interferometric output for multi-task applications.'])

    def test_graphics_are_caption_bounded(self):
        p=self.page
        for y in [160,360]:
            for x in range(100,460,40):
                p.draw_rect((x,y-68,x+22,y-15),fill=(.1,.3,.8))
            p.insert_text((110,y-74),'Spatial frequency')
            p.insert_text((45,y+15),f'Figure {y}. Value on a normalized scale, shown at the detector plane.')
        boxes=figures(p)
        self.assertEqual(len(boxes),2)
        for box,y in zip(boxes,[160,360]):
            self.assertLess(box.y0,y-80)
            self.assertGreater(box.y1,y-16)
            self.assertLess(box.y1,y+6)

    def test_ordinary_citation_is_not_a_picture(self):
        self.page.insert_text((48,180),'Figure 2 shows the recorded energy for each output channel.')
        self.page.insert_text((48,200),'Table 1. Measurement results')
        for x in (40,150,250,360):
            self.page.draw_line((x,210),(x,295))
        self.assertEqual(figures(self.page),[])

    def test_scan_ignored_but_formula_bitmap_retained(self):
        im=Image.new('RGB',(150,100),'gray')
        buf=io.BytesIO()
        im.save(buf,format='PNG')
        self.page.insert_image(self.page.rect,stream=buf.getvalue(),keep_proportion=False)
        box=pdf.Rect(180,104,272,124)
        self.page.insert_image(box,stream=buf.getvalue(),keep_proportion=False)
        actual=figures(self.page)
        self.assertEqual(len(actual),1)
        for x,y in zip(actual[0],box):
            self.assertAlmostEqual(x,y,places=2)


if __name__=='__main__':
    unittest.main()
