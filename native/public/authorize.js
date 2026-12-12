import {initializeExperience} from './experience.js';
import {TrimApp} from './fnos-sdk.js';
initializeExperience();
document.querySelector('#authorize').onclick=async()=>{try{await new TrimApp().openAppSetting();}catch{document.querySelector('#message').textContent='请在飞牛应用中心 → Strata → 设置中授权可读写的模型文件夹，保存后返回本页。';}};
async function poll(){
  try{
    const r=await fetch('./permissions.json',{cache:'no-store'}),p=await r.json();
    document.querySelector('#heading').textContent=p.authorized?'正在启动 Strata…':'请授权模型文件夹';
    document.querySelector('#message').textContent=p.error||(p.authorized?'本地服务准备完成后将自动进入。':'请先选择存放模型的文件夹，并授予读写权限。');
    if(p.authorized&&!p.error){const ready=await fetch('./api/setup',{cache:'no-store'});if(ready.ok&&ready.headers.get('content-type')?.includes('application/json')){const v=await ready.json();if(v.app)location.reload();}}
  }catch{}
  setTimeout(poll,2000);
}poll();
