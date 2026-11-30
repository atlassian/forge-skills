import {mountPicker} from './core.mjs';
// Claude's inline widget exposes a global sendPrompt(text) that posts the text as the user's message.
const root=document.getElementById('forge-module-picker');
mountPicker(root, {
  async send(prompt) {
    if (typeof globalThis.sendPrompt !== 'function') throw new Error('Chat callback unavailable');
    await globalThis.sendPrompt(prompt);
  }
});
