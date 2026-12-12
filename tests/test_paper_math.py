"""Generated regression cases for glyph reconciliation and editable export."""
from io import BytesIO
import unittest

from docx import Document
from docx.oxml.ns import qn
from openpyxl import load_workbook
from PIL import Image
import pymupdf as pdf

from formats import excel, office_math, word
from paper_layout import _layout, figures
from paper_math import overbar_artifacts
from paper_math import (normalize_tex, reconcile, suspect_tex, crop_bounds, glyph_lines,
                        label_for, missing_displays, prose_fragment)


class MathTests(unittest.TestCase):
    def test_font_and_matrix_tex(self):
        m = r'\begin{bmatrix}{\bf Z}&{\rm H}\\u&v\\ \end{bmatrix}'
        clean = normalize_tex(m)
        self.assertIn(r'\mathbf{Z}',clean)
        self.assertIn(r'\mathrm{H}',clean)
        self.assertEqual(clean.count('\\\\'),1)
        self.assertEqual(normalize_tex(clean),clean)
        self.assertEqual(normalize_tex(r'\begin{aligned} a&=b \end{aligned}').replace(' ',''),'a=b')
        self.assertEqual(normalize_tex(r'\operatorname{c o s} x').split(),[r'\cos','x'])
        self.assertEqual(normalize_tex(r'\text{a b}'),r'\text{a b}')
        self.assertEqual(normalize_tex(r'\boldmath \beta'),r'\boldsymbol{\beta}')
        self.assertEqual(normalize_tex(r'\boldmath W'),r'\boldsymbol{W}')

    def test_omml_matrix_and_fraction(self):
        m = r'\begin{pmatrix}{\bf a}&u\\ v&{\rm y}\\\end{pmatrix}'
        fraction = r'\frac{w}{v}'
        objects = office_math([{'code':c} for c in (m,r'\invalidzzz{',fraction)])
        self.assertEqual(len(objects[m].findall('.//'+qn('m:mr'))),2)
        self.assertIsNotNone(objects[fraction].find('.//'+qn('m:f')))
        self.assertNotIn(r'\invalidzzz{',objects)

    def test_use_source_glyphs(self):
        self.assertEqual(reconcile('x = O','x=0'),'x =0')
        self.assertEqual(reconcile('x = O','x=O'),'x = O')
        self.assertEqual(reconcile(r'\theta','cos θ'),r'\cos \theta')
        self.assertEqual(reconcile(r'\theta','θ'),r'\theta')
        self.assertEqual(reconcile(r'z,\d x','z,x'),'z,x')
        self.assertTrue(suspect_tex(r'\d (x)'))
        self.assertFalse(suspect_tex(r'\delta(x)'))

    def test_missed_equation_and_legacy_parentheses(self):
        with pdf.open() as doc:
            p=doc.new_page(width=540,height=780)
            p.insert_text((55,160),'x = y + z')
            p.insert_text((217,160),'ð8aÞ')
            p.insert_text((60,250),'Defined by the expression (6)')
            lines,labels = glyph_lines(p.get_text('rawdict'))
            self.assertEqual([x[1] for x in labels],['8a'])
            found=list(missing_displays(lines,labels,[],540,[]))
            self.assertEqual(len(found),1)
            self.assertEqual(label_for(found[0][0],labels,540)[1],'8a')
            self.assertFalse(list(missing_displays(lines,labels,found,540,[])))
            self.assertFalse(list(missing_displays(lines,labels,[],540,[found[0][0]])))
            self.assertIsNone(label_for(pdf.Rect(0,600,95,622),labels,540)[1])

    def test_dont_include_part_of_number(self):
        r=pdf.Rect(25,55,191,105)
        label=pdf.Rect(190.7,92,202,104)
        limited=crop_bounds(r,pdf.Rect(0,0,400,700),label)
        self.assertLess(limited.x1,label.x0)
        self.assertAlmostEqual(limited.y1,105.7,places=4)

    def test_legacy_math_rule_is_not_body_text(self):
        def fragment(x,y,w,text):
            return pdf.Rect(x,y,x+w,y+8), [(0,0,c) for c in text]
        rule=fragment(40,98,67,'ﬃ'*12)
        hook=fragment(32,98,8,'r')
        lines=[rule,hook,fragment(40,108,66,'1111111111'),fragment(40,210,66,'ﬃ'*12)]
        self.assertFalse(overbar_artifacts(lines,[]))
        eq={'rect':pdf.Rect(22,102,125,122),'code':r'\sqrt{u^2+v^2}'}
        self.assertEqual(overbar_artifacts(lines,[eq]),{tuple(rule[0]),tuple(hook[0])})

    def test_number_below_long_display(self):
        r=pdf.Rect(50,95,295,106)
        tag=pdf.Rect(285,110,299,118)
        labels=[(tag,'12b')]
        self.assertEqual(label_for(r,labels,600,True)[1],'12b')
        self.assertEqual(label_for(r,labels,600,False),(None,None))
        self.assertGreater(crop_bounds(r,pdf.Rect(0,0,600,800),tag).x1,r.x1)
        self.assertEqual(label_for(pdf.Rect(52,65,293,80),labels,600,True),(None,None))

    def test_upright_word_fragment(self):
        with pdf.open() as doc:
            p=doc.new_page()
            p.insert_text((32,88),'Resonance')
            lines,_=glyph_lines(p.get_text('rawdict'))
            glyph=lines[0][1][0]
            r=pdf.Rect(glyph[4],60,glyph[5],94)
            self.assertTrue(prose_fragment(r,lines,'R',False))
            self.assertFalse(prose_fragment(r,lines,'R',True))

    def test_page_band_repetition(self):
        with pdf.open() as doc:
            png=BytesIO()
            Image.new('RGB',(160,40),'blue').save(png,format='PNG')
            for n in range(4):
                p=doc.new_page()
                p.insert_text((120,35),f'Journal issue | {113+n}')
                p.insert_text((120,180),'Journal issue | 118')
                p.insert_image(pdf.Rect(30,22,105,42),stream=png.getvalue())
                p.insert_image(pdf.Rect(30,260,130,285),stream=png.getvalue())
            self.assertEqual(len(figures(doc[0])),2)
            p=doc[2]
            self.assertEqual(len(figures(p)),1)
            l=_layout(p)
            self.assertIn(tuple(l.lines[0].box),l.headers)
            self.assertNotIn(tuple(l.lines[1].box),l.headers)

    def test_export_same_number_and_merged_table(self):
        png=BytesIO()
        Image.new('RGB',(98,38),'white').save(png,format='PNG')
        r=pdf.Rect(28,60,240,94)
        f=dict(page=6,display=True,rect=r,code=r'\sqrt{z}',number='4a',image=png.getvalue())
        grid=[['Series','Scores',None],['ID','Test','Control'],['001','3.5','=n'],['A','', '7'],['B','35.10%', '−0.657'],['C','0.25 ± 0.04','2.02']]
        content=[[(r,'equation',[f]),(r,'table',grid)]]
        d=Document(BytesIO(word(content,[f])[0]))
        self.assertEqual(len(d._element.xpath('//m:oMath')),1)
        self.assertEqual(d.paragraphs[0].text.strip(),'(4a)')
        self.assertEqual(len(d.tables[0].columns),3)
        book=load_workbook(BytesIO(excel(content,[f],[5])[0]))
        tbl=book.worksheets[0]
        self.assertIn('B1:C1',[str(a) for a in tbl.merged_cells.ranges])
        self.assertEqual(tbl['B3'].value,3.5)
        self.assertEqual(tbl['A3'].value,'001')
        self.assertEqual(tbl['C3'].data_type,'s')
        self.assertEqual(tbl['C4'].value,7)
        self.assertAlmostEqual(tbl['B5'].value,.351)
        self.assertEqual(tbl['B5'].number_format,'0.00%')
        self.assertEqual(tbl['C5'].value,-.657)
        self.assertEqual(tbl['B6'].value,'0.25 ± 0.04')
        eq=book['公式 LaTeX']
        self.assertEqual(eq['E2'].value,'(4a)')
        self.assertEqual(eq['C2'].value,f['code'])
        self.assertEqual(len(eq._images),1)


if __name__=='__main__':
    unittest.main()
