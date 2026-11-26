import fs from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { Presentation, PresentationFile, FileBlob } from '@oai/artifact-tool';
import { GlobalFonts } from '@napi-rs/canvas';
import sharp from 'sharp';

const workspaceDir = 'C:/Users/lucas/OneDrive/Documentos/Tesis';
const build = path.join(workspaceDir, 'tmp/presentacion');
const out = path.join(workspaceDir, 'output/presentacion');
const skill = 'C:/Users/lucas/.codex/plugins/cache/openai-primary-runtime/presentations/26.1013.11914/skills/presentations';
const runtimePython = 'C:/Users/lucas/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe';
process.env.RUNTIME_NODE_MODULES='C:/Users/lucas/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules';
process.env.RUNTIME_NODE='C:/Users/lucas/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe';
process.env.RUNTIME_PYTHON=runtimePython;
const D = JSON.parse(await fs.readFile(path.join(build, 'diapositivas.json'), 'utf8'));
GlobalFonts.registerFromPath(path.join(build, 'assets/RobotoSlab-Regular.ttf'), 'Roboto Slab');
GlobalFonts.registerFromPath(path.join(build, 'assets/RobotoSlab-Bold.ttf'), 'Roboto Slab');
const C = {blue:'#00A6D6', dark:'#0C2340', ink:'#151515', gray:'#5C5C5C', light:'#EBF7FB', white:'#FFFFFF'};
const P = Presentation.create({slideSize:{width:1280,height:720}});
const font='Arial', titleFont='Roboto Slab';

function text(slide, name, value, x,y,w,h, size=28, color=C.ink, bold=false, typeface=font, alignment='left') {
  const s=slide.shapes.add({geometry:'textbox',name,position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
  s.text=value;
  s.text.style={fontSize:size,typeface,color,bold,alignment,verticalAlignment:'top',autoFit:'none',wrap:'square',insets:0};
  return s;
}
function rect(slide,name,x,y,w,h,fill) {
  return slide.shapes.add({geometry:'rect',name,position:{left:x,top:y,width:w,height:h},fill,line:{fill:'none',width:0}});
}
function footer(slide,d,i) {
  if(d.source) text(slide,'fuente',d.source,64,674,1080,22,14,C.gray);
  text(slide,'numero',String(i+1).padStart(2,'0'),1190,674,34,24,16,C.gray,false,font,'right');
}
function heading(slide,d) { text(slide,'titulo',d.title,64,42,1160,90,43,C.blue,false,titleFont); }
function label(slide,name,value,x,y,w=550) { text(slide,name,value,x,y,w,34,23,C.blue,true); }
function table(slide,rows,x,y,w,h,widths,size=24) {
  const t=slide.tables.add({rows:rows.length,columns:rows[0].length,left:x,top:y,width:w,height:h,columnWidths:widths,values:rows});
  t.borders.assign({fill:'#D3E1E8',width:0.7,style:'solid'});
  t.styleOptions={headerRow:true,bandedRows:false};
  for(let r=0;r<rows.length;r++) for(let c=0;c<rows[r].length;c++) {
    const cell=t.getCell(r,c);
    cell.fill=r===0?C.blue:(r%2?C.white:C.light);
    cell.text.style={typeface:font,fontSize:r===0?size-1:size,bold:r===0,color:r===0?C.white:C.ink,verticalAlignment:'middle',insets:{left:15,right:15,top:12,bottom:12}};
  }
  return t;
}

await fs.mkdir(out,{recursive:true});
await fs.mkdir(path.join(build,'previews'),{recursive:true});
await sharp(path.join(build,'assets/memory.svg')).resize(640,640).png().toFile(path.join(build,'assets/memory.png'));
const icon=await fs.readFile(path.join(build,'assets/memory.png'));
const tableSlides=[];
for(const [i,d] of D.slides.entries()) {
  const s=P.slides.add(); s.background.fill=C.white;
  s.speakerNotes.text=d.notes;
  if(d.kind==='cover') {
    s.background.fill=C.blue;
    rect(s,'panel-blanco-portada',768,0,512,720,C.white);
    text(s,'titulo-portada',d.title,65,205,650,205,45,C.white,false,titleFont);
    text(s,'subtitulo-portada',D.subtitle,67,413,640,70,27,C.white);
    text(s,'autores',D.authors,67,514,640,38,25,C.white);
    text(s,'institucion',D.institution,67,564,640,40,23,C.white);
    text(s,'fecha',D.date,67,625,640,35,22,C.white);
    s.images.add({blob:icon.buffer.slice(icon.byteOffset,icon.byteOffset+icon.byteLength),contentType:'image/png',alt:'Icono Memory de Google Material Design Icons',fit:'contain',position:{left:880,top:235,width:300,height:300}});
    text(s,'ambito','SQL Server',835,551,390,55,32,C.blue,false,titleFont,'center');
  } else {
    heading(s,d); footer(s,d,i);
    if(d.kind==='variable') {
      label(s,'que-controla','Qué controla',64,163);
      text(s,'mecanismo',d.mechanism,64,206,546,142,28);
      label(s,'por-que','Por qué se elige',670,163);
      text(s,'seleccion',d.selection,670,206,546,142,28);
      label(s,'hipotesis','Hipótesis energética',64,379);
      text(s,'efecto',d.hypothesis,64,422,546,142,27);
      label(s,'condicion','Condición de aplicación',670,379);
      text(s,'aplicacion',d.condition,670,422,546,142,27);
      text(s,'matiz',d.bottom,64,604,1152,54,22,C.dark);
    } else if(d.kind==='energy') {
      text(s,'idea',d.lead,64,145,1152,70,30);
      text(s,'ecuacion',d.formula,64,242,1152,80,52,C.blue,false,font);
      text(s,'ecuacion-secundaria',d.secondary,64,339,1152,60,30,C.dark);
      label(s,'potencia-titulo',d.leftLabel,64,445);
      text(s,'potencia',d.leftText,64,489,546,88,27);
      label(s,'energia-titulo',d.rightLabel,670,445);
      text(s,'energia',d.rightText,670,489,546,88,27);
      text(s,'matiz',d.bottom,64,606,1152,48,23,C.dark);
    } else if(d.kind==='theory') {
      label(s,'potencia-cmos',d.leftLabel,64,166);
      text(s,'formula-cmos',d.leftFormula,64,240,546,73,41,C.blue);
      text(s,'teoria-cmos',d.leftText,64,350,546,165,29);
      label(s,'amdahl',d.rightLabel,670,166);
      text(s,'formula-amdahl',d.rightFormula,670,240,546,73,33,C.blue);
      text(s,'teoria-amdahl',d.rightText,670,350,546,165,29);
      text(s,'matiz',d.bottom,64,588,1152,65,26,C.dark);
    } else if(d.kind==='overview') {
      text(s,'idea',d.lead,64,145,1152,64,28);
      table(s,d.rows,64,232,1152,345,[220,490,442],23); tableSlides.push(i+1);
      text(s,'matiz',d.bottom,64,606,1152,52,23,C.dark);
    } else if(d.kind==='cache') {
      text(s,'idea',d.lead,64,145,1152,76,29);
      label(s,'conjunto-activo',d.leftLabel,64,258);
      text(s,'conjunto-activo-def',d.leftText,64,301,546,100,28);
      label(s,'cache',d.rightLabel,670,258);
      text(s,'cache-def',d.rightText,670,301,546,100,28);
      text(s,'residencia',d.formula,64,447,1152,60,31,C.blue);
      text(s,'fallos',d.secondary,64,516,1152,58,26,C.dark);
      text(s,'matiz',d.bottom,64,609,1152,48,22,C.dark);
    } else if(d.kind==='adhoc') {
      text(s,'idea',d.lead,64,143,1152,74,29);
      table(s,d.rows,64,240,1152,210,[250,451,451],25); tableSlides.push(i+1);
      label(s,'por-que',d.selection,64,488,1152);
      text(s,'seleccion',d.selectionText,64,531,1152,64,27);
      text(s,'matiz',d.bottom,64,610,1152,49,22,C.dark);
    } else if(d.kind==='cursor') {
      text(s,'idea',d.lead,64,143,1152,80,29);
      table(s,d.rows,64,242,1152,235,[220,932],25); tableSlides.push(i+1);
      label(s,'por-que',d.selection,64,508,1152);
      text(s,'seleccion',d.selectionText,64,548,1152,54,26);
      text(s,'matiz',d.bottom,64,614,1152,45,21,C.dark);
    } else if(d.kind==='interaction') {
      table(s,d.rows,64,178,1152,353,[390,762],27); tableSlides.push(i+1);
      text(s,'matiz',d.bottom,64,581,1152,70,28,C.dark);
    } else if(d.kind==='closing') {
      text(s,'idea',d.lead,64,145,1152,74,31);
      for(const [j,a] of d.statements.entries()) {
        label(s,`punto-${j}`,a[0],64,264+j*108,1152);
        text(s,`detalle-${j}`,a[1],64,306+j*108,1152,61,27);
      }
      text(s,'cierre',d.bottom,64,620,1152,44,22,C.dark);
    } else if(d.kind==='references') {
      const n=d.items.length, step=n===4?118:140;
      for(const [j,a] of d.items.entries()) {
        text(s,`id-${j}`,a[0],64,170+j*step,65,42,22,C.blue,true);
        const t=text(s,`referencia-${j}`,a[1],150,166+j*step,1050,step-18,n===4?23:28,C.dark);
        t.text=[[{run:a[1],link:{uri:a[2],isExternal:true}}]];
      }
    }
  }
}

const candidate=path.join(build,'borrador.pptx');
await (await PresentationFile.exportPptx(P)).save(candidate);
for(const [i,s] of P.slides.items.entries()) {
  const blob=await P.export({slide:s,format:'png',scale:1});
  await fs.writeFile(path.join(build,'previews',`diapositiva-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await blob.arrayBuffer()));
}
const {finalizePresentation}=await import(pathToFileURL(path.join(skill,'container_tools/artifact_tool_utils.mjs')).href);
const finalPath=path.join(out,'Variables_SQL_Server_fundamento_teorico.pptx');
const result=await finalizePresentation({
  workspaceDir,candidatePath:candidate,finalPath,pythonExecutable:runtimePython,
  integrityValidatorPath:path.join(skill,'container_tools/inspect_presentation_package_integrity.py'),
  layoutValidatorPath:path.join(skill,'container_tools/inspect_presentation_layout_geometry.py'),
  layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--validate-heading-fit',...tableSlides.flatMap(n=>['--require-native-table-slide',String(n)])],
  explicitTotalSlideCount:D.slides.length,requiredNativeTableOwnerSlides:tableSlides,
  fontPolicy:{basis:'design',families:[font,titleFont]},verifyArtifactToolImport:true,
  receiptPath:path.join(build,'validacion.json')
});
console.log(JSON.stringify({finalPath,slides:D.slides.length,validation:result}));
const imported=await PresentationFile.importPptx(await FileBlob.load(finalPath));
for(const [i,s] of imported.slides.items.entries()) {
  const blob=await imported.export({slide:s,format:'png',scale:1});
  await fs.writeFile(path.join(build,'previews',`final-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await blob.arrayBuffer()));
}
const pdf=await imported.export({format:'pdf'});
await fs.writeFile(path.join(out,'Variables_SQL_Server_fundamento_teorico.pdf'),new Uint8Array(await pdf.arrayBuffer()));
