import fs from 'node:fs';
import path from 'node:path';

export const PREFIX='/app/stratanas';
export function configure(env=process.env){
  for(const key of ['TRIM_APPDEST','TRIM_PKGETC','TRIM_PKGVAR'])
    if(!env[key]||!path.isAbsolute(env[key]))throw Error(`Missing fnOS path: ${key}`);
  const data=(env.TRIM_DATA_SHARE_PATHS||'').split(':').filter(Boolean)[0]||env.TRIM_PKGVAR;
  if(!path.isAbsolute(data)||data==='/')throw Error('Invalid app data directory');
  const roots=[...new Set((env.TRIM_DATA_ACCESSIBLE_PATHS||'').split(':').filter(Boolean))];
  if(roots.some(p=>!path.isAbsolute(p)||p==='/'||p.includes('\0')))throw Error('Invalid authorized model directory');
  fs.mkdirSync(env.TRIM_PKGETC,{recursive:true});fs.mkdirSync(env.TRIM_PKGVAR,{recursive:true});
  const file=path.join(env.TRIM_PKGETC,'native.json');
  let previous={};try{previous=JSON.parse(fs.readFileSync(file,'utf8'));}catch{}
  const config={app:path.resolve(env.TRIM_APPDEST),etc:path.resolve(env.TRIM_PKGETC),run:path.resolve(env.TRIM_PKGVAR),
    data:path.resolve(data),roots,modelRoot:roots.includes(previous.modelRoot)?previous.modelRoot:roots[0]||null,
    // API remains off until enabled through original Serving.
    apiPort:8787};
  const temporary=file+'.tmp';fs.writeFileSync(temporary,JSON.stringify(config,null,2),{mode:0o600});fs.renameSync(temporary,file);
  return {file,config};
}
export function allowedModelPath(candidate,roots){
  try{
    const actual=fs.realpathSync(candidate);
    return roots.some(root=>{const rel=path.relative(fs.realpathSync(root),actual);return !rel||(!rel.startsWith('..'+path.sep)&&rel!=='..'&&!path.isAbsolute(rel));});
  }catch{return false;}
}
