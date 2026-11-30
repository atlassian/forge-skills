// Runtime only updates selection state; all SVGs and buttons are prebuilt.
export function mountPicker(root, bridge) {
  const buttons = [...root.querySelectorAll('button[data-module]')];
  const status = root.querySelector('.fp-status');
  const product = root.dataset.product;
  let pending = false;
  function highlight(key) {
    buttons.forEach((button,i) => {
      const active = button.dataset.module === key;
      button.setAttribute('aria-pressed', String(active));
      button.querySelector('.fp-number').textContent = active ? '✓' : String(i+1);
    });
  }
  function restore(state) {
    if (state?.productId === product && state.pickerVersion === root.dataset.version &&
        buttons.some(b => b.dataset.module === state.moduleKey)) highlight(state.moduleKey);
  }
  bridge.restore?.(restore);
  root.addEventListener('click', async event => {
    const button = event.target.closest?.('button[data-module]');
    if (!button || !root.contains(button) || pending) return;
    pending=true;
    const selection = {
      schemaVersion:1, pickerVersion:root.dataset.version, productId:product,
      product:root.dataset.productLabel, moduleId:button.dataset.id,
      moduleKey:button.dataset.module, moduleName:button.dataset.name,
      source:'bundled-catalog', selectionMethod:'user-click', capabilityCheck:'pending'
    };
    highlight(selection.moduleKey);
    status.hidden=true;
    // State storage is optional. Its failure must never prevent a click handoff.
    try { Promise.resolve(bridge.save?.(selection)).catch(()=>{}); } catch (_) {}
    try {
      // A click is the user's go-ahead: the skill maps this sentence to `forge module add` for the module key.
      const message=`Add ${selection.product} → ${selection.moduleName} (${selection.moduleKey}) to my Forge app.`;
      const outcome=await bridge.send(message, selection);
      if (outcome?.notice) {status.textContent=outcome.notice;status.hidden=false;}
    } catch (_) {
      status.textContent=`${selection.moduleName} is highlighted. Reply “${selection.moduleName}” in the chat to continue.`;
      status.hidden=false;
    } finally {pending=false;}
  });
  return {restore};
}
