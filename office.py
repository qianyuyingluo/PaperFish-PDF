"""Convert a trusted, local, macro-free Office document in a separate process."""
import sys
from pathlib import Path
from win32com.client import DispatchEx

kind=sys.argv[1]
src=str(Path('input.'+kind).resolve())
dst=str(Path('output.pdf').resolve())
app=DispatchEx({'docx':'Word','xlsx':'Excel','pptx':'PowerPoint'}[kind]+'.Application')
old=app.AutomationSecurity
item=None
try:
    app.AutomationSecurity=3
    if kind=='docx':
        app.DisplayAlerts=0
        item=app.Documents.Open(src,False,True,False)
        item.ExportAsFixedFormat(dst,17)
    elif kind=='xlsx':
        app.DisplayAlerts=False
        item=app.Workbooks.Open(src,0,True)
        item.ExportAsFixedFormat(0,dst)
    else:
        item=app.Presentations.Open(src,True,False,False)
        item.SaveAs(dst,32)
finally:
    if item is not None:
        if kind=='pptx':item.Close()
        else:item.Close(False)
    app.AutomationSecurity=old
    if kind!='pptx':app.Quit()
