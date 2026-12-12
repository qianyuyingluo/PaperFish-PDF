from pathlib import Path
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from PIL import Image, ImageDraw, ImageFont
import io, os

out=Path(__file__).resolve().parents[1]/'.test-output'/'fish'
out.mkdir(parents=True,exist_ok=True)
def formula(tex):
    fig=plt.figure(figsize=(5,1))
    fig.text(0,0,'$'+tex+'$',fontsize=22)
    buf=io.BytesIO()
    fig.savefig(buf,format='png',dpi=210,bbox_inches='tight',pad_inches=.02)
    plt.close(fig)
    im=Image.open(buf)
    return ImageReader(im),im.width*72/260,im.height*72/260

c=canvas.Canvas(str(out/'paper.pdf'),pagesize=(595,842))
c.setFont('Helvetica-Bold',19)
c.drawString(60,765,'A short note on wave propagation')
c.setFont('Times-Roman',12)
c.drawString(60,729,'The following relations give the wave number and the normalized integral.')
for y,tex in [(650,r'k=\frac{2\pi}{\lambda}'),(552,r'\int_{0}^{\infty}e^{-x^2}\,dx=\frac{\sqrt{\pi}}{2}'),(459,r'E = mc^2')]:
    im,w,h=formula(tex)
    c.drawImage(im,(595-w)/2,y,w,h,mask='auto')
c.drawString(60,420,'Table 1. Simulated results for three distances.')
c.grid([60,200,340,490],[300,325,350,375,400])
for i,row in enumerate([['Distance','Power','Efficiency'],['100','1.23','0.92'],['250','2.35','0.88'],['500','3.99','0.87']]):
    for x,t in zip([70,210,350],row):c.drawString(x,383-i*25,t)
c.showPage()
c.drawString(70,700,'Part 2. The observation plane.')
c.showPage()
c.drawString(70,700,'Part 3. Conclusion.')
c.save()
form=canvas.Canvas(str(out/'forms.pdf'),pagesize=(595,842))
form.acroForm.textfield(name='field0',x=40,y=745,width=160,height=20)
form.acroForm.checkbox(name='field1',x=40,y=715,size=20)
form.showPage()
form.save()
im=Image.new('RGB',(1300,550),'white')
font=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/'msyh.ttc'
label='研究报告  PaperFish 2026' if font.exists() else 'Research Report  PaperFish 2026'
ImageDraw.Draw(im).text((90,130),label,font=ImageFont.truetype(str(font) if font.exists() else 'arial.ttf',77),fill='black')
im.save(out/'scan.png')
