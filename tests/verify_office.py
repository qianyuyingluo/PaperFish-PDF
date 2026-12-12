from pathlib import Path
from win32com.client import DispatchEx
from shutil import copyfile
out=Path(__file__).resolve().parents[1]/'.test-output'/'fish'
for source in ('web-word.docx','web-excel.xlsx'):
    if not (out/source).is_file():
        raise SystemExit('Run node tests/browser.cjs first.')
word=DispatchEx('Word.Application')
word.DisplayAlerts=0
try:
    target=out/'edit-math-2.docx'
    copyfile(out/'web-word.docx',target)
    d=word.Documents.Open(str(target),False,False,False)
    print('Native equations',d.OMaths.Count,'Tables',d.Tables.Count,flush=True)
    assert d.OMaths.Count==3 and d.Tables.Count==1
    print([eq.Range.Text for eq in d.OMaths])
    eq=d.OMaths.Item(3)
    r=eq.Range.Duplicate
    r.End=r.Start+2
    r.Text='F'
    print('changed',repr(d.OMaths.Item(3).Range.Text))
    d.Save()
    d.Close(False)
    d=word.Documents.Open(str(target),False,True,False)
    assert d.OMaths.Item(3).Range.Text[0] in ('F','𝐹') and d.OMaths.Count==3
    print('Word edit passed')
    d.Close(False)
finally:word.Quit(0)
excel=DispatchEx('Excel.Application')
excel.DisplayAlerts=False
try:
    target=out/'edit-cells.xlsx'
    copyfile(out/'web-excel.xlsx',target)
    w=excel.Workbooks.Open(str(target),0,False)
    sheet=w.Worksheets(1)
    eq=w.Worksheets(2)
    print('Value',sheet.Range('B2').Value,'LaTeX',eq.Range('C2').Value)
    assert sheet.Range('B2').Value==1.23 and 'lambda' in eq.Range('C2').Value
    sheet.Range('B2').Value=9.81
    eq.Range('C2').Value=r'\sqrt{x}'
    w.Save()
    w.Close(False)
    w=excel.Workbooks.Open(str(target),0,True)
    assert w.Worksheets(1).Range('B2').Value==9.81 and w.Worksheets(2).Range('C2').Value==r'\sqrt{x}'
    print('Excel edit passed')
    w.Close(False)
finally:excel.Quit()
