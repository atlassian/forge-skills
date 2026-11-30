import test from 'node:test';
import assert from 'node:assert/strict';
import {parseHTML} from 'linkedom';
import {readFileSync} from 'node:fs';
import {join,resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {runInNewContext} from 'node:vm';
import {mountPicker} from '../core.mjs';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../..');
const catalog=JSON.parse(readFileSync(join(root,'catalog.json'),'utf8'));
// The skill's Python helper (scripts/module_picker.py) owns resolution; these mirror it for the UI checks.
const getProduct=v=>{const p=catalog.products.find(p=>p.id===String(v).toLowerCase()||p.label.toLowerCase()===String(v).toLowerCase());if(!p)throw new Error(`Unknown product: ${v}`);return p;};
const getModules=v=>catalog.modules.filter(m=>m.productId===getProduct(v).id);
const resolveSelection=(product,key)=>{const m=getModules(product).find(m=>m.key===key||m.id===key);if(!m)throw new Error(`Unknown module: ${key}`);return {moduleId:m.id};};
const html=(id,host='codex')=>readFileSync(join(root,'ui',host,`${id}.html`),'utf8');
const dom=(id='jira',host='codex')=>parseHTML(html(id,host));
const tick=()=>new Promise(resolve=>setTimeout(resolve,0));

test('all products resolve and all 14 modules have two safe standalone SVGs',()=>{
  assert.equal(catalog.modules.length,14);
  assert.equal(new Set(catalog.modules.map(m=>m.key)).size,14);
  assert.equal(catalog.products.length,8);
  for(const m of catalog.modules){
    assert.equal(resolveSelection(m.productId,m.key).moduleId,m.id);
    for(const path of Object.values(m.assets)){
      const asset=readFileSync(join(root,path),'utf8');
      assert.match(asset,/<svg /);
      assert.doesNotMatch(asset,/<script|\bon\w+=|(?:href|src)=["']https?:/i);
    }
  }
  assert.throws(()=>resolveSelection('confluence','jira:customField'));
  assert.throws(()=>resolveSelection('jira','../../secrets'));
  assert.throws(()=>getProduct('unknown'));
  assert.equal(getModules('Compass').length,0);
});

test('shipped resources contain only the correct prebuilt options',()=>{
  for(const p of catalog.products.filter(p=>p.wireframesIncluded)){
    const expected=getModules(p.id).map(m=>m.key);
    for(const host of ['codex','claude','mcp']){
      const text=readFileSync(join(root,'ui',host,`${p.id}.html`),'utf8');
      const {document}=parseHTML(text);
      const buttons=[...document.querySelectorAll('button')];
      assert.deepEqual(buttons.map(b=>b.dataset.module),expected);
      assert.equal(document.querySelectorAll('button > svg').length,expected.length);
      assert.equal(document.querySelectorAll('img,iframe,input,select,script[src],link[href]').length,0);
      assert(text.length<1_000_000);
      if(host!=='mcp')assert.doesNotMatch(text,/<html|<body|<!doctype/i);
      if(host==='claude')assert(text.indexOf('<style>')===0&&text.indexOf('<style>')<text.indexOf('id="forge-module-picker"'),'Claude fragment must lead with styles');
    }
  }
});

test('a click returns the canonical selection and state failure does not block it',async()=>{
  const {document,window}=dom();let received;
  mountPicker(document.getElementById('forge-module-picker'),{
    save:async()=>{throw new Error('storage unavailable')},
    send:async(message,selection)=>{received={message,selection}}
  });
  document.querySelector('[data-module="jira:customField"]').dispatchEvent(new window.Event('click',{bubbles:true}));
  await tick();
  assert.equal(received.selection.moduleKey,'jira:customField');
  assert.equal(received.selection.productId,'jira');
  assert.equal(received.message,'Add Jira → Custom field (jira:customField) to my Forge app.');
  assert.equal(document.querySelectorAll('[aria-pressed="true"]').length,1);
});

test('restoring a highlight never sends; invalid or other-product state is ignored',()=>{
  const {document}=dom();let sends=0;
  const controller=mountPicker(document.getElementById('forge-module-picker'),{send:()=>sends++});
  controller.restore({pickerVersion:'1.0.0',productId:'confluence',moduleKey:'jira:customField'});
  assert.equal(document.querySelectorAll('[aria-pressed="true"]').length,0);
  controller.restore({pickerVersion:'1.0.0',productId:'jira',moduleKey:'jira:customField'});
  assert.equal(document.querySelector('[data-module="jira:customField"]').getAttribute('aria-pressed'),'true');
  assert.equal(sends,0);
});

test('failed handoff offers a typed fallback without claiming delivery',async()=>{
  const {document,window}=dom('rovo');
  mountPicker(document.getElementById('forge-module-picker'),{send:async()=>{throw Error('no callback')}});
  document.querySelector('button').dispatchEvent(new window.Event('click',{bubbles:true}));
  await tick();
  assert.equal(document.querySelector('.fp-status').hidden,false);
  assert.match(document.querySelector('.fp-status').textContent,/Reply “Rovo agent”/);
});

test('double click while handoff is pending sends once',async()=>{
  const {document,window}=dom();let sends=0;let finish;
  mountPicker(document.getElementById('forge-module-picker'),{send:()=>{sends++;return new Promise(r=>finish=r)}});
  const b=document.querySelector('button');
  b.dispatchEvent(new window.Event('click',{bubbles:true}));
  b.dispatchEvent(new window.Event('click',{bubbles:true}));
  assert.equal(sends,1);finish();await tick();
});

test('actual prebuilt Codex script hands the click to the host and is inert on load',async()=>{
  const {document,window}=dom();let sent;
  window.openai={sendFollowUpMessage:async payload=>{sent=payload},setWidgetState:async()=>{}};
  const script=document.querySelector('script').textContent;
  runInNewContext(script,{document,window,Promise,setTimeout,console});
  assert.equal(sent,undefined);
  document.querySelector('[data-module="jira:issueContext"]').dispatchEvent(new window.Event('click',{bubbles:true}));
  await tick();assert.match(sent.prompt,/jira:issueContext/);
  assert.equal(sent.title,'Choose issue context');
});

test('actual prebuilt Claude script hands the click to sendPrompt and is inert on load',async()=>{
  const {document,window}=dom('confluence','claude');const sent=[];
  const script=document.querySelector('script').textContent;
  runInNewContext(script,{document,window,Promise,setTimeout,console,sendPrompt:async text=>{sent.push(text)}});
  assert.equal(sent.length,0);
  document.querySelector('[data-module="macro"]').dispatchEvent(new window.Event('click',{bubbles:true}));
  await tick();
  assert.equal(sent.length,1);
  assert.equal(sent[0],'Add Confluence → Macro (macro) to my Forge app.');
  assert.equal(document.querySelector('.fp-status').hidden,true);
});

test('Claude fragment without sendPrompt falls back to a typed reply',async()=>{
  const {document,window}=dom('global','claude');
  runInNewContext(document.querySelector('script').textContent,{document,window,Promise,setTimeout,console});
  document.querySelector('button').dispatchEvent(new window.Event('click',{bubbles:true}));
  await tick();
  assert.equal(document.querySelector('.fp-status').hidden,false);
  assert.match(document.querySelector('.fp-status').textContent,/Reply “Global page”/);
});

const loader=(url,hash,fallback)=>readFileSync(join(root,'ui','claude-loader.html'),'utf8')
  .replace('__FORGE_PICKER_URL__',JSON.stringify(url)).replace('__FORGE_PICKER_SHA256__',JSON.stringify(hash))
  .replace('__FORGE_PICKER_FALLBACK__',JSON.stringify(fallback));
const sha256=async bytes=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(b=>b.toString(16).padStart(2,'0')).join('');
const runLoader=async(code,served)=>{
  const {document,window}=parseHTML(`<!doctype html><html><body>${code}</body></html>`);
  const fetched=[];
  const fetch=async url=>{fetched.push(url);return {ok:true,status:200,arrayBuffer:async()=>served.buffer.slice(served.byteOffset,served.byteOffset+served.byteLength)};};
  runInNewContext(document.querySelector('script').textContent,{document,window,fetch,crypto,TextDecoder,console});
  for(let i=0;i<20&&document.getElementById('forge-picker-loader');i++)await tick();
  return {document,fetched};
};

test('Claude loader mounts the pinned view only when its checksum matches',async()=>{
  const bytes=readFileSync(join(root,'ui/claude/jira.html'));
  const code=loader('https://cdn.example/jira.html',await sha256(bytes),'fallback text');
  assert(Buffer.byteLength(code)<3000,'loader must stay small');
  const {document,fetched}=await runLoader(code,bytes);
  assert.deepEqual(fetched,['https://cdn.example/jira.html']);
  assert.equal(document.getElementById('forge-picker-loader'),null);
  assert.equal(document.querySelectorAll('button[data-module]').length,6);
  const scripts=[...document.querySelectorAll('script')].map(s=>s.textContent);
  assert(scripts.some(t=>t.includes('sendPrompt')),'the view script is re-created so it runs');
});

test('Claude loader shows the typed fallback when the checksum differs',async()=>{
  const bytes=readFileSync(join(root,'ui/claude/jira.html'));
  const code=loader('https://cdn.example/jira.html','0'.repeat(64),'Reply with a number or name: 1. Issue panel');
  const {document}=await runLoader(code,bytes);
  assert.equal(document.querySelectorAll('button[data-module]').length,0);
  assert.equal(document.getElementById('forge-picker-loader').textContent,'Reply with a number or name: 1. Issue panel');
});
