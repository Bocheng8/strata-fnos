import { useEffect, useState } from 'react';
import './NasPages.css';
const assetBase=import.meta.env.BASE_URL.replace(/\/$/,'')+'/fnos';

type Step={title:string;label:string;image:string;alt:string;body:string;tip:string};
export function NasPage({page,onClose}:{page:'tutorial'|'support';onClose?:()=>void}) {
  const [steps,setSteps]=useState<Step[]>([]);
  const [current,setCurrent]=useState(0);
  const [error,setError]=useState('');
  useEffect(()=>{
    if(page!=='tutorial')return;
    const controller=new AbortController();
    fetch(`${assetBase}/guide.json`,{signal:controller.signal}).then(r=>{
      if(!r.ok)throw Error('教程加载失败，请重新打开。');return r.json();
    }).then(setSteps).catch(e=>{if(!controller.signal.aborted)setError(String(e.message));});
    return()=>controller.abort();
  },[page]);
  if(page==='support')return <section className="fnos-page">
    <h2>赞赏支持</h2><p className="fnos-muted">你的一份肯定是我不断更新的动力</p><p className="fnos-muted">如果这个飞牛适配对你有帮助，欢迎自愿赞赏，或交流建议与合作。</p>
    <div className="fnos-support-grid">{[
      ['wechat','微信赞赏','每一份支持，都是继续维护的动力。'],
      ['alipay','支付宝赞赏','感谢你的支持与陪伴。'],
      ['contact','交流与合作','使用建议、沟通交流与合作。'],
    ].map(([file,title,description])=><section className="fnos-support-card" key={file}><h3>{title}</h3><p className="fnos-muted">{description}</p><img src={`${assetBase}/support/${file}.png`} alt={`${title}二维码`}/></section>)}</div>
    <p className="fnos-muted fnos-note">赞赏完全自愿，不影响任何功能。此处赞赏支持飞牛适配与维护，不代表上游 Strata 官方收款。</p>
  </section>;
  if(error)return <p role="alert">{error}</p>;
  if(!steps.length)return <p role="status">正在加载使用教程…</p>;
  const step=steps[current];
  return <section className="fnos-page fnos-guide" aria-roledescription="轮播图" aria-label="Strata 使用教程">
    <div className="fnos-guide-top"><h2>使用教程</h2><span className="fnos-muted">{current+1} / {steps.length}</span></div>
    <figure><img src={`${assetBase}/${step.image}`} alt={step.alt}/></figure>
    <div aria-live="polite"><p className="fnos-eyebrow">{step.label}</p><h3>{step.title}</h3><p>{step.body}</p><p className="fnos-muted">{step.tip}</p></div>
    <footer className="fnos-guide-footer"><div className="fnos-guide-dots">{steps.map((s,i)=><button type="button" key={s.title} aria-label={`第 ${i+1} 步：${s.title}`} aria-current={current===i?'step':undefined} onClick={()=>setCurrent(i)}/>)}</div><div className="fnos-guide-actions"><button type="button" className="st-btn st-btn--secondary" disabled={!current} onClick={()=>setCurrent(i=>i-1)}>上一步</button><button type="button" className="st-btn st-btn--primary" onClick={()=>{if(current===steps.length-1&&onClose)onClose();else setCurrent(i=>i===steps.length-1?0:i+1);}}>{current===steps.length-1?(onClose?'完成并关闭':'重新查看'):'下一步'}</button></div></footer>
  </section>;
}
