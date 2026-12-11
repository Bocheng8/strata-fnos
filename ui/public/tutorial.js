const params = new URLSearchParams(location.search);
const theme = params.get('theme');
if (theme === 'light' || theme === 'dark') document.documentElement.dataset.theme = theme;
const page = params.get('mode') === 'page';
const $ = id => document.getElementById(id);
const steps = await fetch(new URL('./guide.json', import.meta.url)).then(r => { if (!r.ok) throw Error('教程加载失败'); return r.json(); });
let current = 0;
function finish() {
  if (page) { current = 0; render(); return; }
  // Parent validates both this frame's window and its exact same origin.
  parent.postMessage({type:'strata-tutorial-dismiss'}, location.origin);
}
function render() {
  const step = steps[current];
  $('label').textContent = step.label;
  $('title').textContent = step.title;
  $('body').textContent = step.body;
  $('tip').textContent = step.tip;
  $('shot').src = new URL(step.image, import.meta.url).href;
  $('shot').alt = step.alt;
  $('prev').disabled = current === 0;
  $('next').textContent = current === steps.length-1 ? page ? '重新查看' : '完成并关闭' : '下一步';
  $('skip').hidden = page;
  document.querySelectorAll('#dots button').forEach((b,i) => {
    b.setAttribute('aria-current',i===current?'step':'false');
    b.setAttribute('aria-label',`${i+1}/${steps.length} ${steps[i].title}`);
  });
}
steps.forEach((s,i) => { const b=document.createElement('button'); b.type='button'; b.onclick=()=>{current=i;render();}; $('dots').append(b); });
$('next').onclick=()=>{ if(current===steps.length-1) finish(); else {current++;render();} };
$('prev').onclick=()=>{ if(current) {current--;render();} };
$('skip').onclick=finish;
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&!page){e.preventDefault();finish();}
  if(e.key==='ArrowRight'&&current<steps.length-1){current++;render();}
  if(e.key==='ArrowLeft'&&current>0){current--;render();}
});
render();
