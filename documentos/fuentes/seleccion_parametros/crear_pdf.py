from pathlib import Path
from reportlab.pdfgen import canvas
from pypdf import PdfReader
from PIL import Image, ImageChops
base=Path('C:/Users/lucas/OneDrive/Documentos/Tesis')
pre=base/'tmp/presentacion/previews'
out=base/'output/presentacion/Variables_SQL_Server_fundamento_teorico.pdf'
c=canvas.Canvas(str(out),pagesize=(960,540))
c.setTitle('Parámetros de SQL Server para eficiencia energética')
c.setAuthor('Lucas Vargas; José Ramirez - Universidad Nacional de Asunción')
for i in range(1,17):
    c.drawImage(str(pre/f'pdf-{i:02d}.png'),0,0,width=960,height=540)
    c.showPage()
c.save()
assert len(PdfReader(str(out)).pages)==16
changed=[]
for i in range(1,17):
    a=Image.open(pre/f'diapositiva-{i:02d}.png').convert('RGB')
    b=Image.open(pre/f'final-{i:02d}.png').convert('RGB')
    if a.size!=b.size or ImageChops.difference(a,b).getbbox(): changed.append(i)
print({'pdf_pages':16,'pdf_bytes':out.stat().st_size,'draft_vs_final_changed':changed})
