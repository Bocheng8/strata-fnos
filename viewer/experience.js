const key = 'strata-fnos-tutorial-dismissed-v1';
export function showTutorial() {
  if(document.getElementById('nas-tutorial-dialog')) return;
  const dialog=document.createElement('dialog');
  dialog.id='nas-tutorial-dialog';
  dialog.setAttribute('aria-label','Strata 首次使用教程');
  const frame=document.createElement('iframe');
  frame.title='Strata 使用教程';
  frame.src=new URL('./fnos/tutorial.html',import.meta.url).href;
  const close=document.createElement('button');
  close.className='tutorial-close';close.textContent='×';close.setAttribute('aria-label','关闭教程');
  const previous=document.activeElement;
  function finish(){
    try{localStorage.setItem(key,'1');}catch{}
    window.removeEventListener('message',message);
    dialog.close();dialog.remove();
    if(previous instanceof HTMLElement) previous.focus();
  }
  function message(event){
    if(event.source===frame.contentWindow&&event.origin===location.origin&&event.data?.type==='strata-tutorial-dismiss')finish();
  }
  window.addEventListener('message',message);
  close.onclick=finish;
  dialog.addEventListener('cancel',event=>{event.preventDefault();finish();});
  dialog.append(close,frame);document.body.append(dialog);dialog.showModal();close.focus();
}
export function initializeExperience(){
  document.getElementById('tutorial-entry').onclick=showTutorial;
  let dismissed=false;
  try{dismissed=localStorage.getItem(key)==='1';}catch{}
  if(!dismissed)showTutorial();
}
