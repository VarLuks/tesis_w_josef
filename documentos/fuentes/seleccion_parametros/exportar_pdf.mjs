import fs from 'node:fs/promises';
import {PresentationFile,FileBlob} from '@oai/artifact-tool';
import {GlobalFonts} from '@napi-rs/canvas';
const base='C:/Users/lucas/OneDrive/Documentos/Tesis';
GlobalFonts.registerFromPath(`${base}/tmp/presentacion/assets/RobotoSlab-Regular.ttf`,'Roboto Slab');
GlobalFonts.registerFromPath(`${base}/tmp/presentacion/assets/RobotoSlab-Bold.ttf`,'Roboto Slab');
const p=await PresentationFile.importPptx(await FileBlob.load(`${base}/output/presentacion/Variables_SQL_Server_fundamento_teorico.pptx`));
for (const [i,s] of p.slides.items.entries()) {
 const blob=await p.export({slide:s,format:'png',scale:2});
 await fs.writeFile(`${base}/tmp/presentacion/previews/pdf-${String(i+1).padStart(2,'0')}.png`,new Uint8Array(await blob.arrayBuffer()));
}
console.log(`Renderizadas ${p.slides.items.length} diapositivas para PDF.`);
