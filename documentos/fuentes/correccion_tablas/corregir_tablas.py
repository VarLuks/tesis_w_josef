from pathlib import Path
from io import BytesIO
from copy import deepcopy
import re, json
from xml.sax.saxutils import escape
import pdfplumber
from pypdf import PdfReader, PdfWriter, PageObject, Transformation
from pypdf.generic import RectangleObject
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import Table, TableStyle, Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

pdfmetrics.registerFont(TTFont('TimesLocal','C:/Windows/Fonts/times.ttf'))
pdfmetrics.registerFont(TTFont('TimesLocalBold','C:/Windows/Fonts/timesbd.ttf'))
pdfmetrics.registerFont(TTFont('MathLocal','C:/Windows/Fonts/seguisym.ttf'))

ROOT=Path('C:/Users/lucas/OneDrive/Documentos/Tesis')
SRC=ROOT/'inicio tesis.pdf'
TMP=ROOT/'tmp/pdfs/inicio'
OUT=ROOT/'output/pdf/inicio_tesis_tablas_corregidas.pdf'
OUT.parent.mkdir(parents=True,exist_ok=True)
src=PdfReader(SRC)
doc=pdfplumber.open(SRC)
rows=[]
pat=re.compile(r'^(.+?)\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)$')
for pg in doc.pages[5:7]:
    for line in pg.extract_text().splitlines():
        if m:=pat.match(line): rows.append(list(m.groups()))
assert len(rows)==106 and len({r[0] for r in rows})==106

normal=ParagraphStyle('normal',fontName='TimesLocal',fontSize=10,leading=12)
small=ParagraphStyle('small',parent=normal,fontSize=9.5,leading=11.7)
head=ParagraphStyle('head',parent=normal,fontName='TimesLocalBold',alignment=1)
title=ParagraphStyle('title',fontName='TimesLocalBold',fontSize=14,leading=17)
caption=ParagraphStyle('caption',parent=normal,alignment=1)
def para(x,style=normal): return Paragraph(escape(str(x)).replace('\n','<br/>').replace('∝','<font name="MathLocal">∝</font>'),style)
def at(c,text,x,top,width,style=normal):
    p=para(text,style); _,h=p.wrap(width,2000); p.drawOn(c,x,c._pagesize[1]-top-h); return h
def make_table(data,widths,font=small,padding=5):
    cells=[[para(x,head if i==0 else font) for x in row] for i,row in enumerate(data)]
    t=Table(cells,colWidths=widths,hAlign='LEFT')
    t.setStyle(TableStyle([
      ('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),padding),
      ('BOTTOMPADDING',(0,0),(-1,-1),padding),('LEFTPADDING',(0,0),(-1,-1),5),
      ('RIGHTPADDING',(0,0),(-1,-1),5),
      ('LINEABOVE',(0,0),(-1,0),.9,colors.black),
      ('LINEBELOW',(0,0),(-1,0),.6,colors.black),
      ('LINEBELOW',(0,-1),(-1,-1),.9,colors.black),
      ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#f3f3f3')]),
    ]))
    return t

buf=BytesIO(); c=canvas.Canvas(buf,pagesize=landscape(A4))
W,H=landscape(A4); margin=36
at(c,'4. Tabla Comparativa de Parámetros de Eficiencia Energética',margin,30,W-2*margin,title)
selected=[
 ['Parámetro','Unidad','Mín','Máx','Config','Run','Espacio de búsqueda','Impacto físico en eficiencia energética'],
 ['max degree of parallelism','Núcleos lógicos (entero)','0','32767','12','12','[1, Cores]','Acota núcleos activos para reducir potencia dinámica (P ∝ C · V² · f) y elimina esperas ociosas por contención.'],
 ['cost threshold for parallelism','Costo estimado (entero)','0','32767','5','5','[5, 100]','Evita despertar núcleos en consultas livianas, preservando estados C-states en la CPU.'],
 ['max server memory (MB)','Megabytes (MB)','128','2147483647','2147483647','2147483647','[4096, RAM − SO]','Previene paginación a disco secundario, cuyo costo energético por byte supera ampliamente a la DRAM.'],
 ['optimize for ad hoc workloads','Booleano (0/1)','0','1','0','0','{0, 1}','Retiene solo stubs de planes ad-hoc, maximizando RAM para datos y evitando lecturas físicas a disco.'],
 ['cursor threshold','Cantidad de filas (entero)','-1','2147483647','-1','-1','[−1, 1000]','Desacopla la generación de cursores a modo asíncrono, reduciendo tiempo de bloqueo en CPU activa.'],
 ['affinity mask','Máscara de bits (entero)','-2147483648','2147483647','0','0','Subconjuntos válidos','Confinamiento a núcleos específicos para que el planificador del SO suspenda los núcleos libres.'],
]
widths=[103,72,64,64,64,64,85,W-72-516]
t=make_table(selected,widths); tw,th=t.wrap(W-72,H)
assert 70+th+50 < H-28, th
t.drawOn(c,margin,H-70-th)
at(c,'Tabla 1: Parámetros seleccionados para el cromosoma del algoritmo evolutivo de eficiencia energética.',margin,84+th,W-72,caption)
c.showPage(); c.save(); tables1=PdfReader(BytesIO(buf.getvalue()))

# The full dump is kept verbatim and split into three readable portrait pages.
buf=BytesIO(); c=canvas.Canvas(buf,pagesize=A4); W,H=A4
headers=['Nombre del Parámetro','Mínimo','Máximo','Config Value','Run Value']
chunks=[rows[:35],rows[35:70],rows[70:]]
table_bottoms=[]
for i,chunk in enumerate(chunks):
    heading='5. Tabla Completa de Parámetros de la Instancia' if i==0 else 'Tabla 2 - continuación de la página anterior'
    at(c,heading,36,42,W-72,title)
    if i==0:
        at(c,'Tabla 2: Volcado completo de parámetros configurables de la instancia SQL Server (sp_configure).',36,72,W-72,caption)
        top=112
    else: top=78
    t=make_table([headers]+chunk,[W-72-288,72,72,72,72],padding=2)
    _,th=t.wrap(W-72,H)
    assert top+th < H-46, (i,top,th)
    t.drawOn(c,36,H-top-th)
    table_bottoms.append(top+th)
    if i<2: at(c,'Continúa en la siguiente página...',36,top+th+10,W-72,ParagraphStyle('right',parent=small,alignment=2))
    else:
        ref_top=top+th+22
        at(c,'6. Referencias Bibliográficas y Correspondencia de Archivos',36,ref_top,W-72,title)
        at(c,'1. Archivo local: 2998-7716-1-PB.pdf',49,ref_top+25,W-85)
        rh=at(c,'Título formal: Tuning e Performance no SQL Server: Como Melhorar o seu Ambiente e seus Processos',63,ref_top+41,W-99)
        assert ref_top+41+rh < H-57
    c.showPage()
c.save(); tables2=PdfReader(BytesIO(buf.getvalue()))

def piece(target,source_idx,top,bottom,dx=0,dy=0,x0=0,x1=None,scale=1):
    p=deepcopy(src.pages[source_idx]); sh=float(p.mediabox.height)
    if x1 is None: x1=float(p.mediabox.width)
    p.cropbox=RectangleObject([x0,sh-bottom,x1,sh-top])
    target.merge_transformed_page(p,Transformation().scale(scale).translate(dx,dy))

output=[]
for i in range(4): output.append(deepcopy(src.pages[i]))
# Wrap the original oversized bibliography filename on page 4 as well.
p4=PageObject.create_blank_page(width=A4[0],height=A4[1])
piece(p4,3,0,539)
piece(p4,3,553,A4[1])
refbuf=BytesIO(); refcanvas=canvas.Canvas(refbuf,pagesize=A4)
rh=at(refcanvas,'DBMS Throughput. CIDR ’07, pp. 275–283. (Archivo: managing-query-compilation-memory-consumption-to-improve-45d5l6wtuy.pdf).',98.139,540.34,426.27,ParagraphStyle('wrapped-ref',parent=normal,fontSize=10.5,leading=12))
assert 540.34+rh<568.5
refcanvas.save(); p4.merge_page(PdfReader(BytesIO(refbuf.getvalue())).pages[0]); output[3]=p4
p=PageObject.create_blank_page(width=A4[0],height=A4[1])
piece(p,4,0,329)
output.append(p)
output.append(tables1.pages[0])
output.extend(tables2.pages)
# References start directly after Table 2 on its third page.
output.append(deepcopy(src.pages[7]))

# Remove the obsolete page numbers and put the new sequence on every page.
writer=PdfWriter()
for i,p in enumerate(output,1):
    W,H=float(p.mediabox.width),float(p.mediabox.height)
    overlay=BytesIO(); c=canvas.Canvas(overlay,pagesize=(W,H))
    c.setFillColor(colors.white); c.rect(0,24,W,32,stroke=0,fill=1)
    c.setFillColor(colors.black); c.setFont('Times-Roman',11)
    c.drawCentredString(W/2,39,str(i)); c.save()
    p.merge_page(PdfReader(BytesIO(overlay.getvalue())).pages[0]); writer.add_page(p)
writer.add_metadata({'/Title':'Análisis y Selección de Parámetros Configurables en SQL Server para Eficiencia Energética','/Subject':'Corrección de maquetación de tablas del documento original'})
with OUT.open('wb') as f: writer.write(f)

# Numeric contents must match every original dump row exactly.
fixed=pdfplumber.open(OUT)
recovered=[]
for pg in fixed.pages[6:9]:
    for line in pg.extract_text().splitlines():
        if m:=pat.match(line): recovered.append(list(m.groups()))
assert recovered==rows, (len(recovered),len(rows))
for i in [5,6,7,8]:
    page=fixed.pages[i]
    assert all(24 <= ch['x0'] and ch['x1'] <= page.width-24 for ch in page.chars), i+1
report={'output':str(OUT),'page_count':len(fixed.pages),'dump_rows':len(rows),'dump_rows_exact_match':recovered==rows,'table_pages':[6,7,8,9],'table_bottoms':table_bottoms}
(TMP/'validacion.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
