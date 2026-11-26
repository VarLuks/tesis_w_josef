"""Genera el PDF del protocolo desde su Markdown. Requiere reportlab."""
from __future__ import annotations

import re
import textwrap
from html import escape
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer,
    PageBreak, Preformatted, Table, TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'documentos/tecnica/protocolo_experimental_ycsb_codecarbon_evolutivo.md'
OUTPUT = ROOT / 'entregables/documentos/protocolo_experimental_ycsb_codecarbon_evolutivo.pdf'
WIDTH, HEIGHT = A4
MARGIN = 50
CONTENT = WIDTH - 2 * MARGIN


def fonts() -> None:
    candidates = [
        (Path('C:/Windows/Fonts'), ('arial.ttf','arialbd.ttf','ariali.ttf','arialbi.ttf','consola.ttf')),
        (Path('/usr/share/fonts/truetype/dejavu'), ('DejaVuSans.ttf','DejaVuSans-Bold.ttf','DejaVuSans-Oblique.ttf','DejaVuSans-BoldOblique.ttf','DejaVuSansMono.ttf')),
    ]
    for directory, files in candidates:
        if all((directory / name).is_file() for name in files):
            for face, name in zip(('Body','BodyBold','BodyItalic','BodyBoldItalic','Mono'), files):
                pdfmetrics.registerFont(TTFont(face, str(directory / name)))
            pdfmetrics.registerFontFamily('Body',normal='Body',bold='BodyBold',italic='BodyItalic',boldItalic='BodyBoldItalic')
            return
    raise RuntimeError('Se requieren Arial y Consolas o las fuentes DejaVu indicadas.')


fonts()
styles = {
    'body': ParagraphStyle('BodyText',fontName='Body',fontSize=10.8,leading=15.2,spaceAfter=7,textColor=colors.black),
    'h1': ParagraphStyle('SectionHeading',fontName='BodyBold',fontSize=16,leading=20,spaceBefore=18,spaceAfter=10,keepWithNext=True,textColor=colors.black),
    'h2': ParagraphStyle('Subheading',fontName='BodyBold',fontSize=12.1,leading=16,spaceBefore=12,spaceAfter=7,keepWithNext=True,textColor=colors.black),
    'cell': ParagraphStyle('Cell',fontName='Body',fontSize=9.1,leading=12.3,spaceAfter=0),
    'header': ParagraphStyle('Header',fontName='BodyBold',fontSize=9.1,leading=12.3,textColor=colors.white,alignment=TA_LEFT),
    'code': ParagraphStyle('Code',fontName='Mono',fontSize=8.5,leading=12,spaceBefore=4,spaceAfter=10),
    'reference': ParagraphStyle('Reference',fontName='Body',fontSize=9.5,leading=13.2,spaceAfter=8),
    'list': ParagraphStyle('ListItem',fontName='Body',fontSize=10.6,leading=14.8,leftIndent=16,firstLineIndent=-11,spaceAfter=6),
}


def inline(value: str, references: bool = True) -> str:
    value = escape(value)
    value = re.sub(r'\[([^\]]+)\]\((https?://[^\s)]+)\)',lambda m:f'<a href="{m[2]}" color="#174F79"><u>{m[1]}</u></a>',value)
    value = re.sub(r'`([^`]+)`',r'<font name="Mono" size="9">\1</font>',value)
    value = re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',value)
    if references:
        value = re.sub(r'\[(S\d{2}(?:,\s*S\d{2})*)\]',lambda m:'['+', '.join(f'<a href="#{x.strip()}" color="#174F79">{x.strip()}</a>' for x in m[1].split(','))+']',value)
    return value


def widths_for(header: list[str]) -> list[float]:
    first = header[0]
    if first == 'Sistema': return [85,102,145,CONTENT-332]
    if first == 'Workload': return [55,163,104,CONTENT-322]
    if first == 'Candidato': return [111,190,CONTENT-301]
    if first == 'Parámetro': return [124,153,CONTENT-277]
    if first == 'Gen': return [96,183,CONTENT-279]
    if first == 'Componente': return [99,200,CONTENT-299]
    if first == 'Actividad': return [246,72,86,CONTENT-404]
    if first == 'Alcance': return [107,225,86,CONTENT-418]
    if first == 'Etapa': return [80,176,CONTENT-256]
    return [CONTENT/len(header)]*len(header)


def table(rows: list[list[str]]) -> Table:
    cells=[]
    for i,row in enumerate(rows):
        cells.append([Paragraph(inline(x),styles['header' if i==0 else 'cell']) for x in row])
    result=Table(cells,colWidths=widths_for(rows[0]),repeatRows=1,hAlign='LEFT',spaceBefore=5,spaceAfter=12)
    result.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#17354B')),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F4F6F7')]),
        ('GRID',(0,0),(-1,-1),.4,colors.HexColor('#D9D9D9')),
        ('VALIGN',(0,0),(-1,-1),'MIDDLE'),
        ('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),
        ('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6),
    ]))
    return result


class Report(BaseDocTemplate):
    def __init__(self,filename):
        super().__init__(filename,pagesize=A4,leftMargin=MARGIN,rightMargin=MARGIN,topMargin=49,bottomMargin=47,title='Protocolo técnico de experimentación y optimización energética de SQL Server',author='Lucas Vargas; José Ramirez',allowSplitting=True)
        self.addPageTemplates(PageTemplate(id='normal',frames=[Frame(MARGIN,47,CONTENT,HEIGHT-96,id='main',leftPadding=0,bottomPadding=0,rightPadding=0,topPadding=0)],onPage=self.decorate))

    def decorate(self,c,doc):
        c.saveState()
        if doc.page > 2:
            c.setFont('Body',8);c.setFillColor(colors.HexColor('#555555'))
            c.drawString(MARGIN,HEIGHT-27,'SQL Server  |  Protocolo experimental  |  Versión 1.0')
        c.setFont('Body',8);c.setFillColor(colors.HexColor('#555555'))
        c.drawString(MARGIN,25,'Lucas Vargas y José Ramirez  ·  Universidad Nacional de Asunción')
        c.drawRightString(WIDTH-MARGIN,25,str(doc.page))
        c.restoreState()

    def afterFlowable(self,flowable):
        if isinstance(flowable,Paragraph) and flowable.style.name=='SectionHeading':
            text=flowable.getPlainText()
            key='section_'+re.match(r'\d+',text)[0]
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text,key,level=0,closed=False)
            self.notify('TOCEntry',(0,text,self.page,key))


def build() -> None:
    raw=SOURCE.read_text(encoding='utf-8')
    lines=raw.splitlines()
    title=lines[0].removeprefix('# ')
    story=[Spacer(1,64)]
    story.append(Paragraph(escape(title),ParagraphStyle('CoverTitle',fontName='BodyBold',fontSize=24,leading=31,spaceAfter=25)))
    story.append(Paragraph('Diseño de mediciones con YCSB y CodeCarbon<br/>Búsqueda evolutiva y comparación con otros tuners',ParagraphStyle('CoverSubtitle',fontName='Body',fontSize=14,leading=20,spaceAfter=45)))
    story.append(Paragraph('Lucas Vargas y José Ramirez<br/>Universidad Nacional de Asunción',ParagraphStyle('Authors',fontName='Body',fontSize=12,leading=19,spaceAfter=27)))
    story.append(Paragraph('Versión 1.0<br/>25 de noviembre de 2026',styles['body']))
    story.append(Spacer(1,35))
    story.append(Paragraph('La nueva etapa comienza por verificar mecanismos y medición, continúa con sensibilidad e interacciones y termina con búsqueda y confirmación independiente. El presupuesto se ajustará con las duraciones reales del primer piloto.',styles['body']))
    story.append(PageBreak())
    story.append(Paragraph('Contenido',ParagraphStyle('ContentsTitle',fontName='BodyBold',fontSize=20,leading=25,spaceAfter=20)))
    toc=TableOfContents()
    toc.levelStyles=[ParagraphStyle('TOCLevel',fontName='Body',fontSize=10.3,leading=14.5,leftIndent=0,firstLineIndent=0,spaceBefore=8,rightIndent=22)]
    story.append(toc);story.append(PageBreak())
    i=next(i for i,line in enumerate(lines) if line.startswith('## '))
    while i<len(lines):
        line=lines[i].strip()
        if not line: i+=1;continue
        if line.startswith('## '):
            story.append(Paragraph(inline(line[3:]),styles['h1']));i+=1;continue
        if line.startswith('### '):
            story.append(Paragraph(inline(line[4:]),styles['h2']));i+=1;continue
        if line.startswith('```'):
            i+=1;block=[]
            while i<len(lines) and not lines[i].startswith('```'):
                block.extend(textwrap.wrap(lines[i],width=91,replace_whitespace=False,drop_whitespace=False) or [''])
                i+=1
            story.append(Preformatted('\n'.join(block),styles['code']));i+=1;continue
        if line.startswith('|'):
            rows=[]
            while i<len(lines) and lines[i].strip().startswith('|'):
                cells=[x.strip() for x in lines[i].strip().strip('|').split('|')]
                if not all(re.fullmatch(r':?-+:?',x.replace(' ','')) for x in cells): rows.append(cells)
                i+=1
            story.append(table(rows));continue
        if line.startswith('- '):
            text=line[2:]
            ref=re.match(r'\*\*(S\d{2})\*\*',text)
            if ref:
                story.append(Paragraph(f'<a name="{ref[1]}"/>'+inline(text),styles['reference']))
            else: story.append(Paragraph('• '+inline(text),styles['list']))
            i+=1;continue
        ordered=re.match(r'^(\d+)\.\s+(.+)',line)
        if ordered:
            story.append(Paragraph(ordered[1]+'. '+inline(ordered[2]),styles['list']));i+=1;continue
        paragraphs=[line];i+=1
        while i<len(lines) and lines[i].strip() and not re.match(r'^(#|\||```|- |\d+\. )',lines[i].strip()):
            paragraphs.append(lines[i].strip());i+=1
        story.append(Paragraph(inline(' '.join(paragraphs)),styles['body']))
    OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    Report(str(OUTPUT)).multiBuild(story)
    print(OUTPUT)


if __name__=='__main__': build()
