import fs from 'node:fs';
import path from 'node:path';

const broadRoots = new Set(['/', '/etc', '/tmp', '/var', '/usr', '/home', '/root', '/proc', '/sys', '/dev', '/run', '/bin', '/sbin', '/lib', '/lib64', '/boot', '/opt']);
const inside = (root, target) => {
  const relative = path.relative(root, target);
  return relative === '' || (relative !== '..' && !relative.startsWith('..' + path.sep) && !path.isAbsolute(relative));
};
const refusal = () => Object.assign(new Error('该路径未获飞牛授权，请在应用设置中授权文件夹后重试。'), {status:403, code:'outside'});

export function configuredRoots() {
  if (process.env.STRATA_FNOS_FILE_ROOTS === undefined) return null;
  try {
    const roots = JSON.parse(process.env.STRATA_FNOS_FILE_ROOTS);
    if (Array.isArray(roots) && roots.every(root => typeof root === 'string')) return roots;
  } catch {}
  return [];
}

export function assertAuthorizedPath(value, {roots = configuredRoots(), base, missing = false} = {}) {
  if (roots === null) return value;
  if (typeof value !== 'string' || !value || value.includes('\0') || value.includes('\\') || /%(?:00|25|2e|2f|5c)/i.test(value) || value.startsWith('~')) throw refusal();
  if (!path.isAbsolute(value) && !base) throw refusal();
  const target = path.resolve(base || '/', value);
  const grants = roots.flatMap(root => {
    try {
      const normalized = path.resolve(root), real = fs.realpathSync(root);
      return path.isAbsolute(root) && real === normalized && !broadRoots.has(real) && !/^\/(?:etc|proc|sys|dev|root|usr|boot|bin|sbin|lib|lib64)(?:\/|$)/.test(real) ? [{normalized, real}] : [];
    } catch { return []; }
  });
  if (!grants.some(root => inside(root.normalized, target) || inside(root.real, target))) throw refusal();
  let actual, current = target;
  const tail = [];
  for (;;) {
    try { actual = fs.realpathSync(current); break; }
    catch (error) {
      // A dangling symlink is never a new file location.
      try { if (fs.lstatSync(current).isSymbolicLink()) throw refusal(); } catch (entryError) { if (entryError.status) throw entryError; }
      if (!missing || error.code !== 'ENOENT' || path.dirname(current) === current) throw refusal();
      tail.unshift(path.basename(current)); current = path.dirname(current);
    }
  }
  actual = path.join(actual, ...tail);
  if (!grants.some(root => inside(root.real, actual))) throw refusal();
  return actual;
}

export function authorizedPath(value, options) {
  try { assertAuthorizedPath(value, options); return true; } catch { return false; }
}

export function openAuthorizedFile(value, options = {}) {
  const roots = options.roots ?? configuredRoots();
  const target = assertAuthorizedPath(value,{...options,roots});
  const fd = fs.openSync(target, fs.constants.O_RDONLY | (fs.constants.O_NOFOLLOW || 0));
  try {
    // Validate the object actually opened, including if a parent was replaced
    // after path validation. No file contents are read before this check.
    if (roots !== null && process.platform === 'linux') assertAuthorizedPath(fs.realpathSync('/proc/self/fd/' + fd),{roots});
    return fd;
  } catch (error) { fs.closeSync(fd); throw error; }
}

export function readAuthorizedFile(value, options) {
  const fd = openAuthorizedFile(value);
  try { return fs.readFileSync(fd, options); } finally { fs.closeSync(fd); }
}

const pathFields = new Set(['path','paths','directory','folder','dest','destination','data_dir','gguf_dir','gguf_files','model_dir','modelsDir','workspacePath','workspace_path','cwd','workingDirectory','working_directory','filePath','file_path','configPath','config_path']);

export function validatePathParameters(value, {roots = configuredRoots(), relative = false} = {}) {
  if (roots === null || !value || typeof value !== 'object') return;
  for (const [key, item] of Object.entries(value)) {
    if ((pathFields.has(key) || /_(?:path|paths|dir|folder|file|files)$/.test(key) || /(?:Path|Paths|Dir|Directory|Folder|File|Files)$/.test(key)) && item !== '' && item !== null && item !== undefined) {
      for (const candidate of Array.isArray(item) ? item : [item]) {
        if (relative && typeof candidate === 'string' && !path.isAbsolute(candidate) && !candidate.startsWith('~')) {
          if (candidate.includes('\0') || candidate.includes('\\') || /%(?:00|25|2e|2f|5c)/i.test(candidate) || candidate.split('/').includes('..')) throw refusal();
        } else assertAuthorizedPath(candidate, {roots, missing:true});
      }
    } else if (item && typeof item === 'object') validatePathParameters(item, {roots, relative});
  }
}

export function validateRequestPaths(req, payload) {
  const roots = configuredRoots();
  if (roots === null) return;
  const url = new URL(req.url, 'http://localhost');
  const route = url.pathname;
  if (!route.startsWith('/api/')) return;
  const relative = route.startsWith('/api/files/') || route === '/api/workspace/file' || route === '/api/chat/attachments' || route === '/api/timeskip/file';
  for (const [key, value] of url.searchParams) validatePathParameters({[key]:value}, {roots, relative});
  if (payload !== undefined && /^\/api\/(?:native(?:\/|$)|local-models(?:\/|$)|storage\/|workspaces(?:\/|$)|workspace-search$|files\/|chat\/(?:folder|attachments)$|runtime(?:\/|$)|engine(?:\/|$)|artifacts\/open$|timeskip(?:\/|$)|tasks(?:\/|$)|skills\/add$)/.test(route)) {
    const owned = process.env.STRATA_FNOS_CONTROL_STATE;
    const requestRoots = owned && route.startsWith('/api/native/') ? [...roots, owned] : roots;
    validatePathParameters(payload, {roots:requestRoots, relative});
  }
}
