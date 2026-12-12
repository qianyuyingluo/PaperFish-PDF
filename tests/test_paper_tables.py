"""Regression tests for local grid detection. All inputs are constructed in memory."""
import unittest

import pymupdf as pdf

from paper_layout import figures
from paper_tables import detect_tables


class DetectionTest(unittest.TestCase):
    def setUp(self):
        self.doc = pdf.open()
        self.page = self.doc.new_page()
        self.addCleanup(self.doc.close)

    def draw_rows(self, rows):
        for i, row in enumerate(rows):
            for x, txt in zip((50, 139, 218, 286), row):
                if txt:
                    self.page.insert_text((x, 110 + i*16), txt, fontsize=9)

    def test_double_rules_and_grouped_header(self):
        rows = [['Method', 'Accuracy', 'Loss', 'Time'],
                ['First', '91.3', '4.5', '113'],
                ['Second', '97.0', '1.3', '231']]
        self.draw_rows(rows)
        for x in (43, 129, 131, 205, 269, 271, 353):
            self.page.draw_line((x, 98 if x == 205 else 82), (x, 146))
        for y in (82, 98, 113, 115, 130, 146):
            self.page.draw_line((43, y), (353, y))
        self.page.insert_text((167, 94), 'Metrics', fontsize=9)
        self.page.insert_text((291, 94), 'Latency', fontsize=9)
        result = detect_tables(self.page)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0][2], [['', 'Metrics', None, 'Latency']] + rows)

    def test_blank_column_is_preserved(self):
        rows = [['A', 'B', 'C'], ['case', '', '123'], ['case 2', '', '321']]
        self.draw_rows(rows)
        for x in (43, 129, 205, 269):
            self.page.draw_line((x, 98), (x, 146))
        for y in (98, 114, 130, 146):
            self.page.draw_line((43, y), (269, y))
        self.assertEqual(detect_tables(self.page)[0][2], rows)

    def test_unruled_numeric(self):
        rows = [['Class', 'Quantity', 'Time'], ['B', '365', '5'], ['C', '217', '8']]
        self.draw_rows(rows)
        self.assertEqual(detect_tables(self.page)[0][2], rows)

    def test_unruled_grouped_header(self):
        rows = [['Class', 'Quantity', 'Time'], ['B', '365', '5'], ['C', '217', '8']]
        self.draw_rows(rows)
        self.page.insert_text((50, 94), 'Dataset', fontsize=9)
        self.page.insert_text((161, 94), 'Evaluation', fontsize=9)
        self.assertEqual(detect_tables(self.page)[0][2], [['Dataset','Evaluation',None]] + rows)

    def test_unruled_in_facing_prose(self):
        rows = [['Class', 'Quantity', 'Time'], ['B', '365', '5'], ['C', '217', '8']]
        self.draw_rows(rows)
        for k in range(22):
            self.page.insert_text((311,90+12*k),
                                  'These are regular lines of text inside the right column.', fontsize=10)
            if k >= 8:
                self.page.insert_text((48,90+12*k),
                                      'These are regular lines of text inside the left column.', fontsize=10)
        graph_boxes = figures(self.page)
        self.assertEqual(detect_tables(self.page, figures=graph_boxes)[0][2], rows)

    def test_three_horizontal_rules(self):
        rows = [['Class', 'Quantity', 'Time'], ['B', '365', '5'], ['C', '217', '8']]
        self.draw_rows(rows)
        for y in (96, 116, 148):
            self.page.draw_line((43,y), (265,y))
        self.assertEqual(detect_tables(self.page)[0][2], rows)

    def test_sparse_results_multiline_groups_and_caption_below(self):
        for y in (138, 184, 249):
            self.page.draw_line((45,y), (360,y))
        self.page.draw_line((120,161), (360,161))
        def label(x, y, text):
            width=pdf.get_text_length(text,fontsize=9)
            self.page.insert_text((x-width/2,y),text,fontsize=9)
        label(80,157,'Condition')
        label(180,152,'Control')
        label(300,148,'Reference')
        label(300,158,'group')
        for center in (150,270):
            label(center,170,'First')
            label(center,180,'run')
            label(center+60,176,'Second')
        rows=[['Winter','','7.1','8.9','9.2'],
              ['Summer','1.4','6.8','','7.8'],
              ['Spring','','5.6','','8.2'],
              ['Autumn','1.2','','3.7','4.9']]
        for i,row in enumerate(rows):
            for x,txt in zip((80,150,210,270,330),row):
                if txt:
                    label(x,198+i*14,txt)
        label(190,262,'Table 3. Values across several seasons')
        for mode in ('lines','text'):
            found=detect_tables(self.page,mode,figures=[pdf.Rect(40,20,362,119)])
            self.assertEqual(len(found),1)
            self.assertEqual(found[0][2],[['Condition','Control',None,'Reference group',None],
                                          ['','First run','Second','First run','Second']]+rows)

    def test_pseudocode_is_not_a_table(self):
        self.draw_rows([['1:','Initialize state'],['2:','Compute loss'],['3:','Train model']])
        self.assertEqual(detect_tables(self.page,'text'),[])

    def test_figure_rejection(self):
        rows = [['plot', 'scale', 'labels'], ['A', '91', '27'], ['B', '33', '55']]
        self.draw_rows(rows)
        self.assertEqual(detect_tables(self.page, figures=[pdf.Rect(30,90,260,160)]), [])

    def test_duplicate_plot_ticks(self):
        self.draw_rows([['80', '80'], ['70', '70'], ['MOS 60', 'MOS 60'], ['50', '50']])
        self.assertEqual(detect_tables(self.page), [])
        self.assertEqual(detect_tables(self.page, 'text'), [])

    def test_prose_is_not_a_table(self):
        for y in range(100,420,15):
            for x in (40,306):
                self.page.insert_text((x,y), 'Regular aligned prose in two columns of a document.', fontsize=10)
        self.assertEqual(detect_tables(self.page), [])

    def test_blank_page(self):
        self.assertEqual(detect_tables(self.page), [])


if __name__=='__main__':
    unittest.main()
