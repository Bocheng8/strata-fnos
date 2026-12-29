import fs from 'node:fs';
import path from 'node:path';
import {allowedModelPath} from './config.mjs';
import {openAuthorizedFile} from './path-policy.mjs';

export function fileRoots(config) {
  return [...new Set([...config.roots, path.join(config.data,'workspace')])];
}

export function browseFiles(config, directory = '') {
  const roots = fileRoots(config);
  if (!directory) return {path: '', parent: null, entries: roots.filter(root => allowedModelPath(root, roots)).map(root => ({name: root, path: root, directory: true}))};
  if (!allowedModelPath(directory, roots)) throw Error('请先在飞牛应用中心的 Strata 设置中授权该文件夹。');
  const current = fs.realpathSync(directory);
  if (!fs.statSync(current).isDirectory()) throw Error('请选择一个文件夹。');
  const fd = process.platform === 'linux' ? openAuthorizedFile(current,{roots}) : null;
  let entries;
  try {
    entries = fs.readdirSync(fd === null ? current : '/proc/self/fd/'+fd, {withFileTypes:true}).filter(entry => !entry.name.startsWith('.')).flatMap(entry => {
      const target = path.join(current,entry.name);
      if (!allowedModelPath(target,roots)) return [];
      let child;
      try {
        child = process.platform === 'linux' ? openAuthorizedFile(target,{roots}) : null;
        const info = child === null ? fs.statSync(target) : fs.fstatSync(child);
        const directory = info.isDirectory();
        return directory || /\.(gguf|strata)$/i.test(entry.name) ? [{name:entry.name,path:target,directory,bytes:directory?undefined:info.size}] : [];
      } catch { return []; }
      finally { if (child !== null && child !== undefined) fs.closeSync(child); }
    }).sort((a,b) => Number(b.directory)-Number(a.directory) || a.name.localeCompare(b.name,'zh-CN'));
  } finally { if (fd !== null) fs.closeSync(fd); }
  const up = path.dirname(current);
  return {path: current, parent: up !== current && allowedModelPath(up, roots) ? up : '', entries};
}

// Skill imports copy an entire tree. Reject links escaping the granted folders
// before the upstream importer sees them, including links nested several levels deep.
export function validateReadTree(config, directory) {
  const roots = fileRoots(config);
  const pending = [directory], seen = new Set();
  while (pending.length) {
    const target = pending.pop();
    if (!allowedModelPath(target, roots)) throw Error('技能中包含未授权的文件路径。');
    const actual = fs.realpathSync(target);
    if (seen.has(actual)) throw Error('技能中包含循环或重复的符号链接，请使用普通文件夹。');
    seen.add(actual);
    if (seen.size > 10000) throw Error('技能文件过多，请选择具体的技能文件夹。');
    if (fs.statSync(actual).isDirectory()) for (const name of fs.readdirSync(actual)) pending.push(path.join(actual, name));
  }
}

export const validateSkillFolder = validateReadTree;
