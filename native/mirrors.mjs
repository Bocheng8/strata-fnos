import fs from 'node:fs';
import path from 'node:path';
import net from 'node:net';

export const preset='https://hf-mirror.com';
function normalize(value){
  if(typeof value!=='string'||value.length>300||!/^https:\/\/[a-z0-9.-]+(:\d+)?(\/[\w./~-]*)?$/i.test(value))throw Error('请填写 HTTPS 镜像地址，不含账号、参数或令牌。');
  const url=new URL(value);
  if(net.isIP(url.hostname)||!url.hostname.includes('.')||/(^|\.)(localhost|internal|local)$/.test(url.hostname)||url.hostname.endsWith('.'))throw Error('请使用公开镜像域名。');
  return url.href.replace(/\/+$/,'');
}
export function validate({selected,custom}){
  if(!Array.isArray(custom)||custom.length>12)throw Error('最多保存 12 个自定义源。');
  custom=[...new Set(custom.map(normalize))].filter(x=>x!==preset);
  selected=selected===''?'':normalize(selected);
  if(selected && selected!==preset && !custom.includes(selected))throw Error('源未保存。');
  return {selected,custom};
}
export function readSources(etc){
  try{return validate(JSON.parse(fs.readFileSync(path.join(etc,'mirrors.json'),'utf8')));}
  catch{return {selected:'',custom:[]};}
}
export function applySource(env,selected){
  if(!selected)return;
  env.HF_ENDPOINT=normalize(selected);
  env.STRATA_SOURCE='huggingface';
  for(const k of ['HF_TOKEN','HUGGING_FACE_HUB_TOKEN','HUGGINGFACE_HUB_TOKEN','HF_TOKEN_PATH'])delete env[k];
  env.HF_HUB_DISABLE_IMPLICIT_TOKEN='1';
}
export async function sources(req,res,config,active,json){
  const h=req.headers;
  if(h['x-trim-isadmin']!=='true'||!/^\d+$/.test(h['x-trim-userid']||'')||h['x-strata-mirrors']!=='1')return json(res,403,{error:'请使用飞牛管理员账号。'});
  if(req.method==='GET')return json(res,200,{...readSources(config.etc),active,preset});
  if(req.method!=='POST')return json(res,405,{error:'Method not allowed'});
  let body='';
  req.setEncoding('utf8');
  try{
    for await(const part of req){body+=part;if(body.length>8192)return json(res,413,{error:'配置过长'});}
    const value=validate(JSON.parse(body));
    const dest=path.join(config.etc,'mirrors.json');
    fs.writeFileSync(dest+'.tmp',JSON.stringify(value),{mode:0o600});
    fs.renameSync(dest+'.tmp',dest);
    return json(res,200,{...value,active,preset});
  }catch(e){return json(res,400,{error:e.code?'无法保存镜像设置':e.message});}
}
