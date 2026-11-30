import {McpServer} from '@modelcontextprotocol/sdk/server/mcp.js';
import {StdioServerTransport} from '@modelcontextprotocol/sdk/server/stdio.js';
import {registerAppTool,registerAppResource,RESOURCE_MIME_TYPE} from '@modelcontextprotocol/ext-apps/server';
import {readFileSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {z} from 'zod';

// This entry is bundled to scripts/mcp-server.cjs; no install/build is needed at runtime.
const root=resolve(__dirname,'..');
const catalog=JSON.parse(readFileSync(join(root,'catalog.json'),'utf8'));
const server=new McpServer({name:'forge-module-picker',version:catalog.version});
for(const product of catalog.products.filter(p=>p.wireframesIncluded)) {
  const modules=catalog.modules.filter(m=>m.productId===product.id);
  const uri=`ui://forge-module-picker/${catalog.version}/${product.id}.html`;
  registerAppTool(server,`show_${product.id}_modules`,{
    title:`Show ${product.label} module choices`,
    description:`Display the prebuilt ${product.label} wireframe choices after the user has chosen ${product.label}. This only presents options; it makes no selection and performs no Forge setup.`,
    inputSchema:{},
    annotations:{readOnlyHint:true,destructiveHint:false,idempotentHint:true,openWorldHint:false},
    _meta:{ui:{resourceUri:uri}}
  },async()=>({
    content:[{type:'text',text:`Choose a starting module for ${product.label}.\n`+modules.map((m,i)=>`${i+1}. ${m.name} — ${m.subtitle} (${m.key})`).join('\n')+'\nWait for the builder to click or reply. The tool call is not a selection.'}],
    structuredContent:{pickerVersion:catalog.version,productId:product.id,modules:modules.map(m=>({id:m.id,key:m.key,name:m.name,subtitle:m.subtitle}))}
  }));
  registerAppResource(server,`${product.id}-wireframes`,uri,{
    description:`Prebuilt ${product.label} SVG module choices`,
    _meta:{ui:{prefersBorder:false,csp:{connectDomains:[],resourceDomains:[]}}}
  },async()=>({contents:[{uri,mimeType:RESOURCE_MIME_TYPE,text:readFileSync(join(root,'ui','mcp',`${product.id}.html`),'utf8'),
    _meta:{ui:{prefersBorder:false,csp:{connectDomains:[],resourceDomains:[]}}}}]}));
}
server.registerTool('resolve_forge_module_selection',{
  description:'Validate a product/module pair against the bundled pilot. Does not select on behalf of the user, save state, or perform Forge setup.',
  inputSchema:{productId:z.string(),moduleKey:z.string()},
  annotations:{readOnlyHint:true,destructiveHint:false,idempotentHint:true,openWorldHint:false}
},async({productId,moduleKey})=>{
  const m=catalog.modules.find(m=>m.productId===productId&&m.key===moduleKey);
  if(!m)return {isError:true,content:[{type:'text',text:'That product/module pair is not in this bundled pilot. Verify other choices in official documentation.'}]};
  const selection={schemaVersion:1,pickerVersion:catalog.version,productId,product:m.product,moduleId:m.id,moduleKey,moduleName:m.name,source:'bundled-catalog',docs:m.docs,capabilityCheck:'pending'};
  return {structuredContent:selection,content:[{type:'text',text:JSON.stringify(selection)}]};
});
server.connect(new StdioServerTransport()).catch(error=>{console.error(error);process.exitCode=1;});
