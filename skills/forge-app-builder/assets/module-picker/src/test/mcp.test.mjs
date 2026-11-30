import test from 'node:test';
import assert from 'node:assert/strict';
import {Client} from '@modelcontextprotocol/sdk/client/index.js';
import {StdioClientTransport} from '@modelcontextprotocol/sdk/client/stdio.js';
import {fileURLToPath} from 'node:url';
import {dirname,resolve} from 'node:path';

test('bundled stdio server advertises four real UI resources and validates selections',async()=>{
  const path=resolve(dirname(fileURLToPath(import.meta.url)),'../../server/mcp-server.cjs');
  const client=new Client({name:'picker-release-check',version:'1.0.0'},{capabilities:{}});
  const transport=new StdioClientTransport({command:process.execPath,args:[path],stderr:'pipe'});
  try{
    await client.connect(transport);
    const {tools}=await client.listTools();
    assert.equal(tools.length,5);
    for(const product of ['jira','confluence','global','rovo']){
      const tool=tools.find(t=>t.name===`show_${product}_modules`);
      assert(tool?._meta?.ui?.resourceUri);
      const result=await client.callTool({name:tool.name,arguments:{}});
      assert.equal(result.structuredContent.productId,product);
      assert.match(result.content[0].text,/not a selection/);
      const resource=await client.readResource({uri:tool._meta.ui.resourceUri});
      assert.equal(resource.contents[0].mimeType,'text/html;profile=mcp-app');
      assert.match(resource.contents[0].text,new RegExp(`data-product="${product}"`));
      assert.deepEqual(resource.contents[0]._meta.ui.csp.connectDomains,[]);
    }
    const valid=await client.callTool({name:'resolve_forge_module_selection',arguments:{productId:'jira',moduleKey:'jira:customField'}});
    assert.equal(valid.structuredContent.moduleId,'jira-custom-field');
    assert.equal(valid.structuredContent.capabilityCheck,'pending');
    const invalid=await client.callTool({name:'resolve_forge_module_selection',arguments:{productId:'confluence',moduleKey:'jira:customField'}});
    assert.equal(invalid.isError,true);
    await assert.rejects(client.readResource({uri:'ui://forge-module-picker/../../secrets'}));
  }finally{await client.close();}
});
