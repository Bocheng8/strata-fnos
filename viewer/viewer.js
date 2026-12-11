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
