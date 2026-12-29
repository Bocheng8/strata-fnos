"""Apply the same fnOS file grants to upstream file readers and saved references."""
from pathlib import Path
import shutil
from native_updates import patch

ROOT = Path(__file__).resolve().parents[1]


def apply_file_policy(runtime):
    host = runtime/'host/server'
    shutil.copy2(ROOT/'native/path-policy.mjs', host/'fnos-path-policy.mjs')
    imports = {
        'local-models.mjs': 'assertAuthorizedPath,authorizedPath,openAuthorizedFile',
        'gguf.mjs': 'openAuthorizedFile',
        'chat-files.mjs': 'assertAuthorizedPath,authorizedPath,readAuthorizedFile',
        'folder-dialog.mjs': 'assertAuthorizedPath',
        'index.mjs': 'assertAuthorizedPath,authorizedPath,readAuthorizedFile,validateRequestPaths',
        'util.mjs': 'validateRequestPaths',
    }
    for name, symbols in imports.items():
        file = host/name
        text = file.read_text(encoding='utf-8')
        line = f"import {{{symbols}}} from './fnos-path-policy.mjs';\n"
        if text.startswith('#!'):
            first, rest = text.split('\n', 1)
            text = first+'\n'+line+rest
        else:
            text = line+text
        file.write_text(text, encoding='utf-8')

    local = host/'local-models.mjs'
    patch(local, 'try{return realpathSync(path);}', 'try{return assertAuthorizedPath(realpathSync(assertAuthorizedPath(path)));}')
    patch(local, "const path=join(directory,e.name),s=statSync(path);", "const path=join(directory,e.name);if(!authorizedPath(path))return null;const s=statSync(path);")
    patch(local, 'parent:dirname(directory)===directory?null:dirname(directory)', 'parent:dirname(directory)===directory||!authorizedPath(dirname(directory))?null:dirname(directory)')
    patch(local, "fd=openSync(file,'r')", 'fd=openAuthorizedFile(file)')
    patch(local, '&&isAbsolute(v.local.path)', '&&isAbsolute(v.local.path)&&authorizedPath(v.local.path)&&v.local.files.every(f=>authorizedPath(f.path))')
    patch(local, 'const s=statSync(f.path);return s.isFile()', 'assertAuthorizedPath(f.path);const s=statSync(f.path);return s.isFile()')
    patch(host/'gguf.mjs', "const fd=openSync(file,'r');", 'const fd=openAuthorizedFile(file);')

    chat = host/'chat-files.mjs'
    patch(chat, 'try { return statSync(p).isDirectory(); }', 'try { return authorizedPath(p) && statSync(p).isDirectory(); }')
    patch(chat, 'try { return !!p && statSync(p).isDirectory(); }', 'try { return !!p && authorizedPath(p) && statSync(p).isDirectory(); }')
    patch(chat, "set(chatId, dir) {", 'set(chatId, dir) {\n      assertAuthorizedPath(dir);')
    patch(chat, 'let real; try { real = realpathSync(full); }', 'assertAuthorizedPath(root); assertAuthorizedPath(full);\n  let real; try { real = realpathSync(full); }')
    text = chat.read_text(encoding='utf-8')
    assert text.count('readBytes(file)') == 2
    chat.write_text(text.replace('readBytes(file)', 'readAuthorizedFile(file)'), encoding='utf-8')
    patch(host/'folder-dialog.mjs', '  let info;\n  try { info = await stat(text); }', '  text = assertAuthorizedPath(text);\n  let info;\n  try { info = await stat(text); }')

    index = host/'index.mjs'
    patch(index, "    if (path.startsWith('/api/')) {", "    if (path.startsWith('/api/')) {\n      validateRequestPaths(req);")
    patch(index, "    error(res, 500, err.message ?? 'Internal error');", "    error(res, err.status === 403 ? 403 : 500, err.status === 403 ? '该路径未获飞牛授权。' : (err.message ?? 'Internal error'));")
    patch(index, 'let workspaces = loadWorkspaces();', "let workspaces = loadWorkspaces().filter(w=>authorizedPath(w.path));\nif(!workspaces.length)workspaces=[{id:'root',name:WORKSPACE_NAME,path:WORKSPACE}];")
    patch(index, 'function workspaceListing(root = WORKSPACE) {', 'function workspaceListing(root = WORKSPACE) {\n  assertAuthorizedPath(root);')
    patch(index, '      const full = join(dir, name);\n      let st;', '      const full = join(dir, name);\n      if(!authorizedPath(full))continue;\n      let st;')
    patch(index, '    const target = resolve(root, rel);', '    const target = resolve(root, rel);\n    assertAuthorizedPath(root); assertAuthorizedPath(target);')
    patch(index, "text = readFileSync(target, 'utf8');", "text = readAuthorizedFile(target, 'utf8');")
    patch(index, "    if (!target) return error(res, 400, 'Choose a folder first.');", "    if (!target) return error(res, 400, 'Choose a folder first.');\n    assertAuthorizedPath(target);")
    patch(index, "if (wsId) return workspaces.find(w => w.id === wsId)?.path ?? WORKSPACE;", "if (wsId) {const target=workspaces.find(w=>w.id===wsId)?.path??WORKSPACE;return authorizedPath(target)?target:null;}")
    patch(index, '      if (allowed.some(base => target === base || target.startsWith(base + sep))) return target;', '      if (allowed.some(base => target === base || target.startsWith(base + sep)) && authorizedPath(target)) return target;')
    util = host/'util.mjs'
    patch(util, "  try {\n    return JSON.parse(raw);\n  } catch {\n    throw new InvalidJsonError('Body must be JSON');\n  }", "  let body;\n  try { body = JSON.parse(raw); } catch { throw new InvalidJsonError('Body must be JSON'); }\n  validateRequestPaths(req,body);\n  return body;")
