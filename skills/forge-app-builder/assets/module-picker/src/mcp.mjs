import {App} from '@modelcontextprotocol/ext-apps';
import {mountPicker} from './core.mjs';
const root=document.getElementById('forge-module-picker');
const app=new App({name:'Forge module picker',version:'1.0.0'},{});
let ready=false;
const applyTheme=context=>{
  if (context?.theme === 'dark' || context?.theme === 'light')
    document.documentElement.style.colorScheme=context.theme;
};
app.onhostcontextchanged=applyTheme;
app.ontoolinput=()=>{};
app.ontoolresult=()=>{};
mountPicker(root, {
  async send(text) {
    if (!ready) throw new Error('Host connection unavailable');
    const result=await app.sendMessage({role:'user',content:[{type:'text',text}]});
    if (result?.isError) throw new Error('Host declined message');
    return {notice:'Choice handed to chat. If it appears in the message box, send it to continue.'};
  }
});
app.connect().then(()=>{ready=true;applyTheme(app.getHostContext());}).catch(()=>{});
