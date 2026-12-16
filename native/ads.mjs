const noteUrl='https://share.weiyun.com/uOPyRyBP';
const refreshMs=5*60*1000;
const maxBytes=256*1024;
let nextCheck=0,slides=[],checking;

function httpsUrl(value){
  if(typeof value!=='string'||value.length>2048)return null;
  try{
    const url=new URL(value);
    return url.protocol==='https:'&&!url.username&&!url.password?url.href:null;
  }catch{return null;}
}

export function parseNote(html){
  const sync=html.match(/window\.syncData\s*=\s*(\{[^\r\n]*\})\s*;[ \t]*\r?\n/);
  if(!sync)return [];
  const note=JSON.parse(sync[1]).shareInfo?.note_list?.find(item=>item.note_title==='飞牛应用广告');
  if(!note||typeof note.html_content!=='string')return [];
  const body=note.html_content.replace(/<\/(?:p|div|li)>|<br\b[^>]*>/gi,'\n').replace(/<[^>]*>/g,'')
    .replace(/&(?:quot|amp|lt|gt|nbsp|#39|#34);/g,m=>({'&quot;':'"','&amp;':'&','&lt;':'<','&gt;':'>','&nbsp;':' ','&#39;':"'",'&#34;':'"'})[m]);
  const section=body.match(/^[ \t]*Strata[ \t]*[:：]([\s\S]*?)(?=^[ \t]*(?:Basalt|Radiance)[ \t]*[:：]|(?![\s\S]))/im);
  if(!section)return [];
  const value=section[1].trim();
  if(!value||/^(?:none|null|off|无|无广告)$/i.test(value))return [];
  const items=JSON.parse(value);
  return (Array.isArray(items)?items:[items]).slice(0,2).flatMap(item=>{
    const image=httpsUrl(item?.image);
    return image?[{image,href:httpsUrl(item.href),alt:typeof item.alt==='string'?item.alt.trim().slice(0,80):'赞助图片'}]:[];
  });
}

async function refresh(){
  try{
    const response=await fetch(noteUrl,{redirect:'error',signal:AbortSignal.timeout(4500)});
    if(!response.ok||!response.body)throw Error('Note unavailable');
    const reader=response.body.getReader();
    const decoder=new TextDecoder();let bytes=0,text='';
    try{
      for(;;){
        const {done,value}=await reader.read();
        if(done)break;
        bytes+=value.length;
        if(bytes>maxBytes){await reader.cancel();throw Error('Note exceeds limit');}
        text+=decoder.decode(value,{stream:true});
      }
    }finally{reader.releaseLock();}
    slides=parseNote(text+decoder.decode());
    nextCheck=Date.now()+refreshMs;
  }catch{
    slides=[];
    nextCheck=Date.now()+60000;
  }
}
export async function ads(){
  if(Date.now()>=nextCheck){
    checking??=refresh().finally(()=>{checking=undefined;});
    await checking;
  }
  return slides;
}
