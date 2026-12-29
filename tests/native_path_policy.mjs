import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {tmpdir} from 'node:os';
import {pathToFileURL} from 'node:url';
import {assertAuthorizedPath,validatePathParameters,validateRequestPaths,readAuthorizedFile} from '../native/path-policy.mjs';
import {browseFiles} from '../native/files.mjs';

const base=fs.realpathSync(fs.mkdtempSync(path.join(tmpdir(),'strata-file-policy-')));
const allowed=path.join(base,'allowed'),outside=path.join(base,'allowed-other'),data=path.join(base,'data');
for(const directory of [allowed,outside,path.join(data,'workspace')])fs.mkdirSync(directory,{recursive:true});
const previous=process.env.STRATA_FNOS_FILE_ROOTS;
process.env.STRATA_FNOS_FILE_ROOTS=JSON.stringify([allowed,path.join(data,'workspace')]);
const denied=error=>error?.status===403;
try {
  fs.writeFileSync(path.join(allowed,'正常.txt'),'Authorized text');
  fs.writeFileSync(path.join(outside,'secret.txt'),'HOST-ONLY-DO-NOT-EXPOSE');
  fs.symlinkSync(outside,path.join(allowed,'escape'),'dir');
  fs.symlinkSync(path.join(outside,'secret.txt'),path.join(allowed,'escape.strata'));
  assert.equal(readAuthorizedFile(path.join(allowed,'正常.txt'),'utf8'),'Authorized text');
  assert.equal(assertAuthorizedPath(path.join(allowed,'new/sub/file'),{missing:true}),path.join(allowed,'new/sub/file'));
  for(const target of ['/', '/etc','/etc/ssh','/tmp',outside,path.join(allowed,'../allowed-other'),path.join(allowed,'escape/secret.txt'),path.join(allowed,'escape.strata'),path.join(allowed,'%2e%2e%2fsecret'),path.join(allowed,'%252e%252e%252fsecret'),path.join(data,'home')]) {
    assert.throws(()=>assertAuthorizedPath(target),denied,target);
    assert.throws(()=>validatePathParameters({args:{nested:{path:target}}}),denied,target);
  }
  assert.throws(()=>validatePathParameters({gguf_files:[path.join(outside,'secret.txt')]}),denied);
  const listing=browseFiles({roots:[allowed],data},allowed);
  assert.ok(!listing.entries.some(entry=>entry.name.startsWith('escape')));
  assert.throws(()=>assertAuthorizedPath('/etc/ssh',{roots:['/etc/ssh']}),denied);
  assert.throws(()=>assertAuthorizedPath('/tmp',{roots:['/tmp']}),denied);

  if(process.platform==='linux') {
    const folder=path.join(allowed,'race'),old=path.join(allowed,'race-old');fs.mkdirSync(folder);
    const target=path.join(folder,'secret.txt');fs.writeFileSync(target,'safe');
    const open=fs.openSync;
    fs.openSync=function(file,...args){
      if(file===target){fs.renameSync(folder,old);fs.symlinkSync(outside,folder,'dir');}
      return open.call(fs,file,...args);
    };
    try { assert.throws(()=>readAuthorizedFile(target),denied,'A replaced parent must be checked against the actual open descriptor'); }
    finally { fs.openSync=open; }
  }

  const runtime=path.resolve(process.argv[2]||'.native-build/runtime');
  const local=await import(pathToFileURL(path.join(runtime,'host/server/local-models.mjs')));
  const gguf=await import(pathToFileURL(path.join(runtime,'host/server/gguf.mjs')));
  const chat=await import(pathToFileURL(path.join(runtime,'host/server/chat-files.mjs')));
  const {openArtifact}=await import(pathToFileURL(path.join(runtime,'host/server/artifacts.mjs')));
  const examples=path.join(base,'examples');fs.mkdirSync(examples);
  fs.writeFileSync(path.join(examples,'demo.txt'),'preview');
  validateRequestPaths({url:'/api/artifacts/open'},{path:'/examples/demo.txt',action:'open'});
  let launched=false;
  await openArtifact({path:'/examples/demo.txt',action:'open'},{examplesDir:examples,launch:async()=>{launched=true;}});
  assert.ok(launched,'Virtual preview paths retain their isolated handler');
  await assert.rejects(openArtifact({path:'/etc/passwd',action:'open'},{examplesDir:examples}),error=>error.status===400);
  await assert.rejects(openArtifact({path:'/examples/../allowed-other/secret.txt',action:'open'},{examplesDir:examples}),error=>error.status===400);
  assert.throws(()=>local.browseLocalModels(outside));
  assert.throws(()=>local.inspectLocalModel(path.join(allowed,'escape.strata')));
  assert.throws(()=>gguf.readGGUF(path.join(outside,'secret.txt')),denied);
  assert.throws(()=>chat.resolveChatFile(outside,'secret.txt'),denied);
  assert.throws(()=>chat.rawFile(allowed,'escape/secret.txt'),denied);
  assert.equal(chat.previewFile(allowed,'正常.txt','test').text,'Authorized text');
  const legacy=path.join(data,'legacy');fs.mkdirSync(legacy);
  fs.writeFileSync(path.join(legacy,'local-models.json'),JSON.stringify({models:[{id:'local-outside',local:{path:path.join(outside,'secret.txt'),files:[{path:path.join(outside,'secret.txt')}]}}]}));
  assert.deepEqual(local.createLocalModels(legacy).list(),[]);
  assert.ok(fs.readFileSync(path.join(legacy,'local-models.json'),'utf8').includes('local-outside'),'Old data must be retained while invalid references are hidden');
  console.log('PASS: shared roots, system paths, traversal, encoding, sibling prefix, symlinks, descriptor race, model readers and legacy references');
} finally {
  if(previous===undefined)delete process.env.STRATA_FNOS_FILE_ROOTS;else process.env.STRATA_FNOS_FILE_ROOTS=previous;
  assert.equal(path.dirname(base),fs.realpathSync(tmpdir()));
  assert.ok(path.basename(base).startsWith('strata-file-policy-'));
  fs.rmSync(base,{recursive:true,force:true});
}
