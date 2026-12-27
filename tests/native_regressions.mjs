import assert from 'node:assert/strict';
import {mkdtempSync, mkdirSync, writeFileSync, symlinkSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {browseFiles, validateSkillFolder} from '../native/files.mjs';

const root = path.resolve('.native-build/runtime');
const {createControl} = await import(pathToFileURL(path.join(root,'host/server/control-runtime.mjs')));
const {checkComponentUpdates} = await import(pathToFileURL(path.join(root,'host/server/updates.mjs')));
const offered=await checkComponentUpdates({control:{version:'test',updateCheck:async options=>{
  assert.equal(options.wantEngine,true,'A new NAS without a prepared model must still be offered an engine');
  return {engine:{status:'install',offered:{version:'test',size:1000}},control:{status:'current'}};
}}});
assert.equal(offered.engine.canInstall,true);
const calls = [];
const control = createControl({
  control: {dir: path.join(root,'control'), python: 'python3', entry: 'strata.py', bundle: {version:'test'}},
  env: {}, log: () => {},
  run: async args => { calls.push(args); return {code:0,json:{ok:true,engine:{status:'current'},results:[]},stderr:''}; },
});
await control.updateCheck();
assert.ok(calls.at(-1).includes('--check'));
await control.update({engine:true,control:false,wantEngine:true});
assert.ok(calls.at(-1).includes('--no-control'));
assert.ok(calls.at(-1).includes('--want-engine'));
assert.ok(!calls.at(-1).includes('--no-engine'));
await assert.rejects(control.update({engine:false,control:true}),/飞牛应用中心/);
assert.equal(calls.length,2,'Blocked Control update must never spawn a subprocess');

const temporary = mkdtempSync(path.join(tmpdir(),'strata-nas-files-'));
try {
  const models=path.join(temporary,'models'), data=path.join(temporary,'data'), outside=path.join(temporary,'outside');
  for (const folder of [models,data,outside]) mkdirSync(folder);
  const skill=path.join(models,'中文技能'); mkdirSync(skill);
  writeFileSync(path.join(skill,'SKILL.md'),'# Test skill');
  writeFileSync(path.join(models,'已有模型.gguf'),'GGUF');
  writeFileSync(path.join(outside,'private.gguf'),'private');
  symlinkSync(outside,path.join(models,'outside'),'dir');
  const config={roots:[models],data};
  const listed=browseFiles(config,models);
  assert.ok(listed.entries.some(entry=>entry.name==='已有模型.gguf'&&!entry.directory));
  assert.ok(listed.entries.some(entry=>entry.name==='中文技能'&&entry.directory));
  assert.ok(!listed.entries.some(entry=>entry.name==='outside'));
  assert.throws(()=>browseFiles(config,outside));
  assert.throws(()=>browseFiles(config,path.join(models,'../outside')));
  validateSkillFolder(config,skill);
  symlinkSync(outside,path.join(skill,'escape'),'dir');
  assert.throws(()=>validateSkillFolder(config,skill));
} finally { rmSync(temporary,{recursive:true,force:true}); }

console.log('PASS: online engine check/update reaches original Control, Control self-update blocked, NAS path and symlink authorization');
