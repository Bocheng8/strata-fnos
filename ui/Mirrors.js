// Added to the fnOS prefix script so existing offline runtimes also get the panel.
(()=>{
  const endpoint='/app/stratanas/native/mirrors';
  async function request(value){
    const response=await fetch(endpoint,{method:value?'POST':'GET',headers:{'X-Strata-Mirrors':'1','Content-Type':'application/json'},body:value?JSON.stringify(value):undefined});
    const data=await response.json();
    if(!response.ok)throw Error(data.error||'无法读取下载源');
    return data;
  }
  function mount(note){
    const panel=document.createElement('details');
    panel.className='fnos-mirrors';
    panel.style.cssText='margin:10px 0;padding:12px;border:1px solid #8885;border-radius:12px;overflow-wrap:anywhere';
    panel.innerHTML='<summary style="cursor:pointer;font-weight:600">模型下载加速源</summary>'+
      '<div style="display:grid;gap:10px;margin-top:12px">'+
      '<small>HF 镜像仅用于模型下载。Strata 和 Control 通过飞牛应用中心更新，推理引擎在应用内手动导入。私有模型请恢复原下载源设置。</small>'+
      '<select aria-label="模型下载加速源" style="width:100%;min-width:0;padding:8px"></select>'+
      '<input type="url" aria-label="自定义镜像地址" placeholder="https://mirror.example.com" maxlength="300" style="min-width:0;padding:8px">'+
      '<div style="display:flex;gap:8px;flex-wrap:wrap"><button type="button">添加并选用</button><button type="button">移除所选源</button><button type="button">保存设置</button></div>'+
      '<small role="status"></small></div>';
    note.after(panel);
    const select=panel.querySelector('select'),input=panel.querySelector('input'),status=panel.querySelector('small[role]');
    const [add,remove,save]=panel.querySelectorAll('button');
    let data,busy=false;
    function controls(){
      select.disabled=input.disabled=add.disabled=save.disabled=busy||!data;
      remove.disabled=busy||!data?.custom.includes(select.value);
    }
    function render(saved){
      select.replaceChildren(new Option('使用 Strata 原下载源设置',''),new Option('HF-Mirror · hf-mirror.com',data.preset),...data.custom.map(x=>new Option(x,x)));
      select.value=data.selected;
      status.textContent=(saved?'已保存。':'')+'当前生效：'+(data.active||'Strata 原设置')+(data.selected!==data.active?'。请等下载和推理结束后，在飞牛应用中心停止并重新启动 Strata，使新设置生效。':'');
      controls();
    }
    async function update(value){
      busy=true;controls();
      try{data=await request(value);input.value='';render(!!value);}
      catch(e){status.textContent=e.message;}
      finally{busy=false;controls();}
    }
    select.onchange=()=>{controls();status.textContent='点击保存设置后，在飞牛应用中心重启 Strata 生效。';};
    add.onclick=()=>{
      const url=input.value.trim().replace(/\/+$/,'');
      if(!url){status.textContent='请先填写镜像地址。';return;}
      update({selected:url,custom:[...new Set([...data.custom,url])]});
    };
    remove.onclick=()=>update({selected:data.selected===select.value?'':data.selected,custom:data.custom.filter(x=>x!==select.value)});
    save.onclick=()=>update({selected:select.value,custom:data.custom});
    controls();
    panel.ontoggle=()=>{if(panel.open&&!busy)update();};
  }
  function scan(){
    for(const note of document.querySelectorAll('.fnos-download-notice')){
      if(!note.nextElementSibling?.matches('.fnos-mirrors'))mount(note);
    }
  }
  new MutationObserver(scan).observe(document.documentElement,{childList:true,subtree:true});
  scan();
})();
