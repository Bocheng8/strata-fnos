import { initializeExperience } from './experience.js';
initializeExperience();
async function start() {
const permission = await fetch(new URL('permissions.json', location.href), {cache:'no-store'}).then(r=>r.json());
if (!permission.authorized) {
  const status = document.querySelector('#status');
  status.dataset.state='authorization';
  status.innerHTML = '<div class="authorization-card"><img src="./fnos/strata.png" width="64" height="64" alt="Strata"><h2>选择模型文件夹</h2><p>请在飞牛应用设置中为 Strata 授权模型文件夹。下载的模型和已有模型均使用授权目录。</p><button id="authorize" style="padding:12px 20px;border-radius:10px">授权模型文件夹</button><p><a href="" style="color:#9cf">授权保存后刷新</a></p></div>';
  if(permission.error)status.querySelector('p').textContent=permission.error;
  if(!permission.required){
    status.querySelector('h2').textContent='检查模型文件夹';
    status.querySelector('p').textContent=permission.error||'请检查 Docker 模型目录的读写权限与 PUID / PGID 设置，然后重新启动容器。';
    document.querySelector('#authorize').hidden=true;
  }
  document.querySelector('#authorize').onclick = async () => {
    try { const {TrimApp}=await import('./fnos-sdk.js'); await new TrimApp().openAppSetting(); }
    catch { status.querySelector('p').textContent='请打开：飞牛应用中心 → Strata → 设置 → 可访问文件夹，授权模型目录并保存。'; }
  };
  return;
}
const status = document.querySelector('#status');
const { default: RFB } = await import('./core/rfb.js');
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
}
start().catch(error=>{document.querySelector('#status').textContent='连接失败，请刷新：'+error.message;});
