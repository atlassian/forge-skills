import {build} from 'esbuild';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {dirname,resolve,join} from 'node:path';
const src=dirname(fileURLToPath(import.meta.url));
const root=resolve(src,'..');
const catalog=JSON.parse(readFileSync(join(root,'catalog.json'),'utf8'));
const css=readFileSync(join(src,'picker.css'),'utf8');
const escape=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
function svg(m) {
  let text=readFileSync(join(root,m.assets.dark),'utf8');
  const match=text.match(/ style="([^"]+)"/);
  if(!match)throw new Error(`Missing palette on ${m.id}`);
  // Substitute colour tokens only; preserve every approved shape and coordinate.
  const palette=[...match[1].matchAll(/--([\w-]+):(#[A-Fa-f0-9]+);/g)];
  text=text.replace(match[0],'');
  for(const [,key,value] of palette) {
    text=text.replaceAll(`fill="${value}"`,`fill="var(--${key})"`)
      .replaceAll(`stroke="${value}"`,`stroke="var(--${key})"`);
  }
  return text.replace('<svg ','<svg class="fp-scene" ');
}
async function bundle(name) {
  const result=await build({entryPoints:[join(src,`${name}.mjs`)],bundle:true,write:false,
    format:'iife',platform:'browser',target:'es2022',minify:true,legalComments:'inline',metafile:true});
  return {code:result.outputFiles[0].text.replaceAll('</script','<\\/script'),inputs:Object.keys(result.metafile.inputs)};
}
const codex=await bundle('codex');const mcp=await bundle('mcp');const claude=await bundle('claude');
// Claude's widget streams in, so its fragment leads with styles, and it signals theme via prefers-color-scheme or data-mode.
const claudeCss='.forge-picker{color-scheme:light dark;font-family:var(--font-sans,Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif)}\n'+
  ':root[data-mode="dark"] .forge-picker{color-scheme:dark}\n:root[data-mode="light"] .forge-picker{color-scheme:light}';
for(const p of catalog.products.filter(p=>p.wireframesIncluded)) {
  const modules=catalog.modules.filter(m=>m.productId===p.id);
  const buttons=modules.map((m,i)=>`<button type="button" class="fp-choice cursor-interaction" data-id="${escape(m.id)}" data-module="${escape(m.key)}" data-name="${escape(m.name)}" aria-pressed="false" aria-label="Choose ${escape(m.name)}: ${escape(m.subtitle)}">\n${svg(m)}\n<span class="fp-caption"><span class="fp-number" aria-hidden="true">${i+1}</span><span><span class="fp-name">${escape(m.name)}</span><span class="fp-description">${escape(m.subtitle)}</span></span></span>\n</button>`).join('\n');
  const picker=`<div id="forge-module-picker" class="forge-picker" data-product="${p.id}" data-product-label="${escape(p.label)}" data-version="${catalog.version}" aria-label="Choose a ${escape(p.label)} module">\n<div class="fp-grid">\n${buttons}\n</div>\n<div class="fp-status" aria-live="polite" hidden></div>\n</div>`;
  const markup=`${picker}\n<style>\n${css}\n</style>`;
  for(const host of ['codex','mcp','claude'])mkdirSync(join(root,'ui',host),{recursive:true});
  writeFileSync(join(root,'ui','codex',`${p.id}.html`),`${markup}\n<script>\n${codex.code}\n</script>\n`);
  writeFileSync(join(root,'ui','claude',`${p.id}.html`),`<style>\n${css}${claudeCss}\n</style>\n${picker}\n<script>\n${claude.code}\n</script>\n`);
  writeFileSync(join(root,'ui','mcp',`${p.id}.html`),`<!doctype html>\n<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${escape(p.label)} module choices</title><style>:root{color-scheme:light dark}body{margin:0;background:transparent}</style></head><body>\n${markup}\n<script>\n${mcp.code}\n</script>\n</body></html>\n`);
}
const server=await build({entryPoints:[join(src,'server.mjs')],outfile:join(root,'server','mcp-server.cjs'),bundle:true,
  format:'cjs',platform:'node',target:'node20',minify:true,legalComments:'inline',metafile:true});
const inputs=[...new Set([...codex.inputs,...mcp.inputs,...claude.inputs,...Object.keys(server.metafile.inputs)])];
writeFileSync(join(root,'src','build-inputs.json'),JSON.stringify(inputs.map(p=>p.slice(p.indexOf('node_modules/'))).filter(p=>p.startsWith('node_modules/')),null,2)+'\n');
console.log('Built 4 Codex fragments, 4 Claude fragments, 4 MCP Apps resources and a dependency-free runtime server.');
