import {mountPicker} from './core.mjs';
const root=document.getElementById('forge-module-picker');
mountPicker(root, {
  restore(apply) {
    apply(window.openai?.widgetState?.modelContent);
    window.addEventListener('openai:set_globals', e => apply(e.detail?.globals?.widgetState?.modelContent));
  },
  async save(selection) {
    if (typeof window.openai?.setWidgetState === 'function')
      await window.openai.setWidgetState({modelContent:selection,privateContent:null});
  },
  async send(prompt, selection) {
    if (typeof window.openai?.sendFollowUpMessage !== 'function') throw new Error('Chat callback unavailable');
    await window.openai.sendFollowUpMessage({prompt,title:`Choose ${selection.moduleName.toLowerCase()}`});
  }
});
