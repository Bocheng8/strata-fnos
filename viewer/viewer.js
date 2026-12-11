import RFB from './core/rfb.js';
const status = document.querySelector('#status');
const base = new URL('.', location.href);
const credential = await fetch(new URL('session.json', base), {cache: 'no-store'}).then(r => {
  if (!r.ok) throw new Error('连接凭据加载失败');
  return r.json();
});
const endpoint = new URL('websockify', base);
endpoint.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
const desktop = new RFB(document.querySelector('#desktop'), endpoint.href, {credentials: {password: credential.password}});
desktop.scaleViewport = true;
desktop.resizeSession = true;
desktop.qualityLevel = 8;
desktop.compressionLevel = 2;
desktop.addEventListener('connect', () => { status.style.display = 'none'; });
desktop.addEventListener('disconnect', () => { status.style.display = 'grid'; status.textContent = 'Strata 连接已断开，请重新打开应用。'; });
// Keep copy/paste useful through the canvas, including Serving's API-key copy button.
const copy = document.querySelector('#clipboard');
let remoteClipboard = '';
desktop.addEventListener('clipboard', event => {
  remoteClipboard = event.detail.text;
  copy.hidden = false;
});
copy.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(remoteClipboard);
    copy.hidden = true;
  } catch {
    const field = document.createElement('textarea');
    field.value = remoteClipboard;
    field.style.cssText = 'position:fixed;right:12px;bottom:56px;width:340px;height:120px;z-index:10';
    document.body.append(field);
    field.focus();field.select();
    field.addEventListener('blur', () => field.remove(), {once:true});
  }
});
document.addEventListener('paste', event => {
  const text = event.clipboardData?.getData('text/plain');
  if (!text) return;
  event.preventDefault();
  desktop.clipboardPasteFrom(text);
  setTimeout(() => {
    desktop.sendKey(0xffe3, 'ControlLeft', true);
    desktop.sendKey(0x76, 'KeyV', true);
    desktop.sendKey(0x76, 'KeyV', false);
    desktop.sendKey(0xffe3, 'ControlLeft', false);
  }, 100);
});
