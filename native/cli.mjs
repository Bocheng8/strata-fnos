import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import {spawn} from 'node:child_process';
import {setTimeout as delay} from 'node:timers/promises';
import {configure,PREFIX} from './config.mjs';

const action=process.argv[2];
const identity='strata-native-gateway-v1';
async function health(config){
  return new Promise(resolve=>{
    const r=http.get({socketPath:path.join(config.app,'app.sock'),path:PREFIX+'/native/health',timeout:1500},res=>{
      let body='';res.on('data',b=>body+=b);res.on('end',()=>{try{const v=JSON.parse(body);resolve(v.identity===identity?v:null);}catch{resolve(null);}});
    });r.on('error',()=>resolve(null));r.on('timeout',()=>r.destroy());
  });
}
try{
  const file=path.join(process.env.TRIM_PKGETC,'native.json');
  const config=action==='configure'?configure().config:JSON.parse(fs.readFileSync(file,'utf8'));
  const pidFile=path.join(config.run,'native.pid');
  if(action==='configure'){
    const live=await health(config);if(live)process.kill(live.pid,'SIGHUP');
  }else if(action==='start'){
    if(!await health(config)){
      const log=fs.openSync(path.join(config.run,'native.log'),'a',0o600);
      const child=spawn(process.execPath,[path.join(config.app,'native/service.mjs'),file],{detached:true,stdio:['ignore',log,log],env:{...process.env,STRATA_NATIVE_CONFIG:file}});
      child.unref();fs.closeSync(log);
      fs.writeFileSync(pidFile,String(child.pid),{mode:0o600});
      let ready=false;
      for(let i=0;i<100;i++){if(await health(config)){ready=true;break;}await delay(100);}
      if(!ready)throw Error('本地网关未能启动，请检查应用日志 native.log。');
    }
  }else if(action==='status'){
    process.exitCode=await health(config)?0:3;
  }else if(action==='stop'){
    const live=await health(config);
    if(live){process.kill(live.pid,'SIGTERM');for(let i=0;i<120;i++){if(!await health(config))break;await delay(250);}}
    // Never signal an unverified recycled PID from a stale file.
    fs.rmSync(pidFile,{force:true});
  }else throw Error('Unknown lifecycle action');
}catch(error){
  const message=String(error.message||error);
  if(process.env.TRIM_TEMP_LOGFILE)try{fs.writeFileSync(process.env.TRIM_TEMP_LOGFILE,message);}catch{}
  console.error(message);process.exitCode=1;
}
