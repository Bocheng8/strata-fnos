import {ads} from './ads.mjs';
import {readSources,applySource,sources} from './mirrors.mjs';
let activeMirror='';
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import net from 'node:net';
import {spawn} from 'node:child_process';
import {setTimeout as delay} from 'node:timers/promises';
import {PREFIX,allowedModelPath} from './config.mjs';
import {gpuEnvironment} from './gpu.mjs';
import {browseFiles,fileRoots,validateSkillFolder,validateReadTree} from './files.mjs';
import {assertAuthorizedPath,validatePathParameters} from './path-policy.mjs';

const file=process.argv[2];
let config=JSON.parse(fs.readFileSync(file,'utf8')), child=null, hostPort=null, permission={}, stopping=false, generation=0;
const runtime=fs.readFileSync(path.join(config.run,'native-runtime.path'),'utf8').trim();
const socket=path.join(config.app,'app.sock');
const mime={'.woff2':'font/woff2','.woff':'font/woff','.wasm':'application/wasm','.webp':'image/webp','.ico':'image/x-icon','.mjs':'text/javascript','.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json','.png':'image/png','.jpg':'image/jpeg','.svg':'image/svg+xml'};
function json(res,status,value){res.writeHead(status,{'content-type':'application/json','cache-control':'no-store'});res.end(JSON.stringify(value));}
function staticFile(res,root,name){
  const target=path.resolve(root,name);
  if(!target.startsWith(path.resolve(root)+path.sep)||!fs.existsSync(target)||!fs.statSync(target).isFile()){res.writeHead(404);res.end();return;}
  res.writeHead(200,{'content-type':mime[path.extname(target)]||'application/octet-stream','cache-control':'no-store','content-security-policy':"frame-ancestors 'self'"});
  fs.createReadStream(target).pipe(res);
}
async function freePort(preferred=0){
  for(let candidate=preferred;candidate<=(preferred?preferred+100:0);candidate++){
    try{return await new Promise((resolve,reject)=>{const s=net.createServer();s.once('error',reject);s.listen(candidate,'127.0.0.1',()=>{const n=s.address().port;s.close(()=>resolve(n));});});}catch{}
  }throw Error('No available local application port');
}
function ownedLink(link,target){
  try{const s=fs.lstatSync(link);if(!s.isSymbolicLink())throw Error('Existing model directory needs explicit migration; files were retained');fs.unlinkSync(link);}catch(e){if(e.code!=='ENOENT')throw e;}
  fs.symlinkSync(target,link,'dir');
}
async function endHost(){
  const old=child;child=null;hostPort=null;
  if(!old)return;
  old.kill('SIGTERM');
  for(let i=0;i<600&&old.exitCode===null&&old.signalCode===null;i++)await delay(100);
  if(old.exitCode===null&&old.signalCode===null)old.kill('SIGKILL');
}
async function reload(){
  const thisGeneration=++generation;
  await endHost();config=JSON.parse(fs.readFileSync(file,'utf8'));
  permission={required:true,authorized:false,modelRoot:config.modelRoot};
  if(!config.modelRoot)return;
  try{fs.accessSync(config.modelRoot,fs.constants.R_OK|fs.constants.W_OK|fs.constants.X_OK);if(!allowedModelPath(config.modelRoot,config.roots))throw Error('Model directory is no longer authorized');}
  catch{permission.error='模型目录不可读写，请在飞牛应用设置中授权可读写的文件夹。';return;}
  const data=config.data,home=path.join(data,'home'),state=path.join(data,'state');
  for(const p of [data,home,state,path.join(data,'workspace'),path.join(config.run,'logs')])fs.mkdirSync(p,{recursive:true});
  // No chmod/chown or file migration is performed inside authorized model folders.
  ownedLink(path.join(state,'models'),config.modelRoot);
  const stateFile=path.join(state,'data/state.json');
  if(fs.existsSync(stateFile)){
    const saved=JSON.parse(fs.readFileSync(stateFile,'utf8'));
    if(saved.modelsDir&&!allowedModelPath(saved.modelsDir,config.roots)){
      fs.copyFileSync(stateFile,stateFile+'.before-native-backup');saved.modelsDir=config.modelRoot;fs.writeFileSync(stateFile,JSON.stringify(saved));
    }
  }
  const alias=path.join(state,'Strata-data/models');
  if(fs.existsSync(path.dirname(alias))){try{if(fs.lstatSync(alias).isSymbolicLink())ownedLink(alias,config.modelRoot);}catch(e){if(e.code!=='ENOENT')throw e;}}
  permission.authorized=true;
  const port=await freePort();const apiPort=await freePort(config.apiPort);
  if(thisGeneration!==generation||stopping)return;
  const env={...process.env,...gpuEnvironment(runtime),HOME:home,XDG_DATA_HOME:path.join(home,'.local/share'),XDG_CONFIG_HOME:path.join(home,'.config'),XDG_STATE_HOME:path.join(home,'.local/state'),
    STRATA_HOME:state,STRATA_MODELS_DIR:config.modelRoot,STRATA_WORKSPACE:path.join(data,'workspace'),STRATA_FNOS_FILE_ROOTS:JSON.stringify(fileRoots(config)),STRATA_FNOS_CONTROL_STATE:path.join(state,'Strata-data'),STRATA_COMPONENTS_DIR:path.join(home,'.local/share/strata/components'),
    STRATA_CONTROL_DIR:path.join(runtime,'control'),STRATA_HARNESS_DIR:path.join(runtime,'harness'),STRATA_PACKAGED:'1',STRATA_REAL_ENGINE:'1',STRATA_NO_ACQUIRE:'1',
    STRATA_FNOS_COMPAT:path.join(runtime,'compat'),
    STRATA_PORT:String(port),STRATA_BIND:'127.0.0.1',STRATA_SHARE_PORT:String(apiPort),STRATA_UI_MODE:'browser',STRATA_APP_VERSION:JSON.parse(fs.readFileSync(path.join(runtime,'native-runtime-manifest.json'),'utf8')).upstream,STRATA_EXIT_WITH_PARENT:'1',
    PATH:[path.join(runtime,'node'),path.join(runtime,'control/python/bin'),path.join(runtime,'bin'),process.env.PATH||'/usr/bin:/bin'].join(':'),
    STRATA_BROWSER_PATH:path.join(runtime,'bin/chromium'),STRATA_BROWSER_LOG:path.join(config.run,'logs/browser.log'),STRATA_BROWSER_HEADLESS:'1',
    NODE_ENV:'production',HF_HOME:path.join(config.modelRoot,'.cache/huggingface'),HF_HUB_CACHE:path.join(config.modelRoot,'.cache/huggingface/hub'),MODELSCOPE_CACHE:path.join(config.modelRoot,'.cache/modelscope'),TORCH_HOME:path.join(config.modelRoot,'.cache/torch')};
  activeMirror=readSources(config.etc).selected;
  applySource(env,activeMirror);
  delete env.PYTHONHOME;delete env.PYTHONPATH;delete env.STRATA_API_KEY;
  const log=fs.openSync(path.join(config.run,'logs/host.log'),'a',0o600);
  child=spawn(path.join(runtime,'node/node'),[path.join(runtime,'host/server/index.mjs'),'--dist',path.join(runtime,'host/dist')],{cwd:path.join(runtime,'host'),env,stdio:['pipe',log,log]});fs.closeSync(log);
  const started=child;
  started.once('error',e=>{permission.error='Strata 服务启动失败：'+e.message;console.error(e);});
  started.once('exit',(code,signal)=>{
    if(child===started){hostPort=null;permission.error='Strata 服务已停止，请在应用中心重启；详情见应用日志。';console.error('Strata host exited',code,signal);}
  });
  hostPort=port;
  fs.writeFileSync(path.join(config.run,'ports.json'),JSON.stringify({host:port,api:apiPort}));
}
function trustedRequest(req){
  const site=req.headers['sec-fetch-site'];
  if(site==='cross-site'||site==='same-site'||req.headers['x-trim-isadmin']==='false')return false;
  const origin=req.headers.origin;
  if(origin){try{
    const h=String(req.headers['x-forwarded-host']||req.headers.host||'').split(',')[0].trim();
    // fnOS documents identity headers, but does not promise forwarded Host headers.
    // A browser-controlled same-origin flag plus the gateway admin identity handles
    // gateways that replace Host. The original launch-token check still applies.
    const source=new URL(origin);
    // Plain HTTP NAS pages may omit Fetch Metadata. Only accept a matching
    // app referrer with an authenticated administrator on this socket.
    const ref=!site && req.headers.referer && new URL(req.headers.referer);
    const ownPage=ref && ref.origin===source.origin && ref.pathname.startsWith(PREFIX+'/');
    if(source.host!==h&&!((site==='same-origin'||ownPage)&&/^\d+$/.test(req.headers['x-trim-userid']||'')&&req.headers['x-trim-isadmin']==='true'))return false;
  }catch{return false;}}
  return true;
}
function upstreamHeaders(req){
  const h={...req.headers,host:`127.0.0.1:${hostPort}`};
  if(h.origin)h.origin=`http://127.0.0.1:${hostPort}`;
  if(h.referer)h.referer=`http://127.0.0.1:${hostPort}/`;
  if(h['sec-fetch-site'])h['sec-fetch-site']='same-origin';
  delete h['x-forwarded-host'];return h;
}
const server=http.createServer(async(req,res)=>{

  let pathname;try{pathname=new URL(req.url,'http://localhost').pathname;}catch{return json(res,400,{error:'Bad request'});}
  const asset=pathname.slice(PREFIX.length);
  // Only compiled public files, never HTML, API routes, model data or launch tokens.
  if((req.method==='GET'||req.method==='HEAD') && req.url.split('?')[0]===pathname &&
     pathname.startsWith(PREFIX+'/') &&
     /^\/(?:assets|fonts|icons|examples)\/(?:[\w-]+\/)*[\w.-]+\.(?:js|mjs|css|woff2?|svg|png|jpg|webp|ico|wasm)$/i.test(asset)){
    if(req.headers['x-trim-isadmin']==='false'||['cross-site','same-site'].includes(req.headers['sec-fetch-site']))
      return json(res,403,{error:'Forbidden'});
    res.setHeader('Cross-Origin-Resource-Policy','same-origin');
    res.setHeader('X-Content-Type-Options','nosniff');
    return staticFile(res,path.join(runtime,'host/dist'),asset.slice(1));
  }
  if(!trustedRequest(req))return json(res,403,{error:'Cross-origin access is not allowed'});
  if(pathname===PREFIX+'/native/health')return json(res,200,{identity:'strata-native-gateway-v1',pid:process.pid,authorized:permission.authorized===true,hostStarted:!!hostPort});
  if(pathname===PREFIX+'/permissions.json')return json(res,200,permission);
  if(!pathname.startsWith(PREFIX+'/'))return json(res,404,{error:'Unknown application path'});
  const sub=pathname.slice(PREFIX.length);
  if(sub==='/native/ads'&&req.method==='GET')return json(res,200,{slides:await ads()});
  if(sub==='/native/mirrors')return sources(req,res,config,activeMirror,json);
  if(sub==='/native/files'&&req.method==='GET'){
    if(req.headers['x-trim-isadmin']!=='true'||!/^\d+$/.test(req.headers['x-trim-userid']||'')||req.headers['x-strata-files']!=='1')return json(res,403,{error:'请使用飞牛管理员账号选择文件。'});
    try{return json(res,200,browseFiles(config,new URL(req.url,'http://localhost').searchParams.get('path')||''));}
    catch(e){return json(res,400,{error:e.message});}
  }
  if(sub.startsWith('/fnos/')){try{return staticFile(res,path.join(config.app,'public/fnos'),decodeURIComponent(sub.slice(6)));}catch{return json(res,400,{error:'Invalid path'});}}
  if(sub==='/experience.js')return staticFile(res,path.join(config.app,'public'),'experience.js');
  if(sub==='/authorize.js')return staticFile(res,path.join(config.app,'public'),'authorize.js');
  if(sub==='/fnos-sdk.js')return staticFile(res,path.join(config.app,'public'),'fnos-sdk.js');
  if(!permission.authorized||!hostPort){return staticFile(res,path.join(config.app,'public'),'index.html');}
  const upstreamPath=req.url.slice(PREFIX.length)||'/';
  if(sub.startsWith('/api/')){
    try{
      for(const [key,value] of new URL(req.url,'http://localhost').searchParams)validatePathParameters({[key]:value},{roots:fileRoots(config),relative:sub.startsWith('/api/files/')||sub==='/api/workspace/file'||sub==='/api/timeskip/file'});
    }catch(error){return json(res,403,{error:error.message});}
  }
  if(sub==='/api/local-models/browse'&&(req.method==='GET'||req.method==='HEAD')){
    try{
      const requested=new URL(req.url,'http://localhost').searchParams.get('directory')||config.modelRoot;
      const listing=browseFiles(config,assertAuthorizedPath(requested,{roots:config.roots}));
      const entries=listing.entries.filter(entry=>allowedModelPath(entry.path,config.roots)).map(entry=>({name:entry.name,path:entry.path,kind:entry.directory?'folder':'model',...(entry.directory?{}:{bytes:entry.bytes})}));
      const parent=listing.parent&&allowedModelPath(listing.parent,config.roots)?listing.parent:null;
      return json(res,200,{directory:listing.path,parent,entries,shortcuts:config.roots.filter(root=>allowedModelPath(root,config.roots)).map(root=>({name:path.basename(root),path:root})),truncated:false});
    }catch(error){return json(res,403,{error:error.message});}
  }
  // Only model-directory changes are restricted here; original host retains its launch-token/CSRF checks.
  // Artifact paths are virtual /examples assets; its own handler confines real paths to examplesDir.
  const pathRoute=/^\/api\/(?:native(?:\/|$)|local-models(?:\/|$)|storage\/|workspaces(?:\/|$)|workspace-search$|files\/|chat\/(?:folder|attachments)$|runtime(?:\/|$)|engine(?:\/|$)|timeskip(?:\/|$)|tasks(?:\/|$)|skills\/add$)/.test(sub);
  if(pathRoute&&['POST','PATCH','PUT'].includes(req.method)&&sub!=='/api/engine/from-file'){
    const blocks=[];let length=0;for await(const b of req){length+=b.length;if(length>65536)return json(res,413,{error:'Request too large'});blocks.push(b);}
    const bytes=Buffer.concat(blocks);let payload;try{payload=JSON.parse(bytes);}catch{return json(res,400,{error:'Invalid JSON'});}
    const roots=fileRoots(config),alias=path.join(config.data,'state/Strata-data');
    if(sub.startsWith('/api/native/')&&allowedModelPath(path.join(alias,'models'),config.roots))roots.push(alias);
    try{validatePathParameters(payload,{roots,relative:sub.startsWith('/api/files/')||sub==='/api/chat/attachments'});}
    catch(error){return json(res,403,{error:error.message});}
    if(sub==='/api/skills/add'&&payload.path){try{validateSkillFolder(config,payload.path);}catch(e){return json(res,400,{error:e.message});}}
    if(['/api/native/local/preview','/api/native/files/scan','/api/native/files/verify','/api/local-models/inspect','/api/local-models'].includes(sub)&&payload.path){
      try{validateReadTree(config,payload.path);}catch(error){return json(res,403,{error:error.message});}
    }
    if(sub==='/api/native/operations'&&payload.args?.gguf_dir){try{validateReadTree(config,payload.args.gguf_dir);}catch(error){return json(res,403,{error:error.message});}}
    const r=http.request({host:'127.0.0.1',port:hostPort,path:upstreamPath,method:req.method,headers:upstreamHeaders(req)},response=>{res.writeHead(response.statusCode,response.headers);response.pipe(res);});
    r.on('error',()=>json(res,503,{error:'Strata is starting; refresh shortly'}));r.end(bytes);return;
  }
  const proxy=http.request({host:'127.0.0.1',port:hostPort,path:upstreamPath,method:req.method,headers:upstreamHeaders(req)},response=>{
    const headers={...response.headers};if(headers.location?.startsWith('/'))headers.location=PREFIX+headers.location;
    // HTTP browsers may omit Sec-Fetch-Site. Preserve the app referrer for
    // same-origin POSTs so the gateway can authenticate their source even when
    // fnOS rewrites Host. The referrer is still suppressed for external sites.
    if(sub==='/' && /^text\/html\b/i.test(headers['content-type']||''))headers['referrer-policy']='same-origin';
    res.writeHead(response.statusCode,headers);response.pipe(res);
  });
  proxy.on('error',()=>{if(!res.headersSent){if(sub==='/')staticFile(res,path.join(config.app,'public'),'index.html');else json(res,503,{error:'Strata 正在启动，请稍后刷新。'});}else res.destroy();});
  res.on('close',()=>proxy.destroy());req.pipe(proxy);
});
server.on('upgrade',(req,client,head)=>{
  if(!trustedRequest(req)||!hostPort||!req.url.startsWith(PREFIX+'/'))return client.destroy();
  const upstream=net.connect(hostPort,'127.0.0.1',()=>{
    const headers=upstreamHeaders(req);upstream.write(`${req.method} ${req.url.slice(PREFIX.length)} HTTP/${req.httpVersion}\r\n`+Object.entries(headers).map(([k,v])=>`${k}: ${v}`).join('\r\n')+'\r\n\r\n');
    if(head.length)upstream.write(head);client.pipe(upstream);upstream.pipe(client);
  });upstream.on('error',()=>client.destroy());client.on('error',()=>upstream.destroy());client.on('close',()=>upstream.destroy());
});
if(fs.existsSync(socket)){
  const stat=fs.lstatSync(socket);if(!stat.isSocket())throw Error('Gateway path is not a socket');
  const active=await new Promise((resolve,reject)=>{
    const probe=net.connect(socket,()=>{probe.destroy();resolve(true);});
    probe.setTimeout(1500,()=>{probe.destroy();reject(Error('现有 Strata 服务未响应，请先在应用中心停止旧版。'));});
    probe.once('error',e=>{if(['ECONNREFUSED','ENOENT'].includes(e.code))resolve(false);else reject(e);});
  });
  if(active)throw Error('Strata 已有其他实例运行，请先停止旧版应用。');
  // A previous container may have used the administrator UID. Only the stale
  // socket inside this app's own installation directory is removed.
  try{fs.unlinkSync(socket);}catch(e){if(e.code!=='ENOENT')throw e;}
}
await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(socket,resolve);});fs.chmodSync(socket,0o666);
console.log('Native fnOS gateway ready',socket);
reload().catch(e=>{permission.error=e.message;console.error(e);});
process.on('SIGHUP',()=>reload().catch(e=>{permission.error=e.message;console.error(e);}));
async function stop(){if(stopping)return;stopping=true;++generation;await endHost();server.close();try{fs.unlinkSync(socket);}catch{}process.exit(0);}
process.on('SIGTERM',stop);process.on('SIGINT',stop);
