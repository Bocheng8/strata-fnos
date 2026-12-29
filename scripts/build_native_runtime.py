"""Build an offline POSIX runtime from the hash-pinned official Linux distribution."""
import hashlib
import json
import shutil
import subprocess
import tarfile
import os
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'.native-build'

def run(*args,cwd=WORK):
    subprocess.run(args,cwd=cwd,check=True)

def main():
    WORK.mkdir(exist_ok=True)
    lock=json.loads((ROOT/'upstream.lock.json').read_text())
    URL,SHA=(lock['nativeDesktop'][k] for k in ('url','sha256'))
    image=WORK/Path(URL).name
    if not image.exists():run('curl','-fL','--retry','4',URL,'-o',str(image))
    assert hashlib.sha256(image.read_bytes()).hexdigest()==SHA,'Official AppImage checksum mismatch'
    image.chmod(0o755)
    with (WORK/'extract.log').open('w') as log:subprocess.run([str(image),'--appimage-extract'],cwd=WORK,check=True,stdout=log)
    resources=next((WORK/'squashfs-root').rglob('host/server/index.mjs')).parents[2]
    output=WORK/'runtime';output.mkdir(exist_ok=True)
    # Copy the original Node host, locked Python Control and agent harness. No Tauri/X11/VNC needed.
    for name in ('node','control','harness','host'):
        origin=resources/name
        if not origin.exists():raise FileNotFoundError(f'Missing upstream component: {origin}')
        shutil.copytree(origin,output/name,symlinks=True,dirs_exist_ok=True)
    control=lock['nativeControl'];control_archive=WORK/'control.tar.gz'
    run('curl','-fL','--retry','4',control['url'],'-o',str(control_archive))
    assert hashlib.sha256(control_archive.read_bytes()).hexdigest()==control['sha256'],'Control checksum mismatch'
    control_stage=WORK/'control-update';control_stage.mkdir(exist_ok=True)
    with tarfile.open(control_archive) as t:t.extractall(control_stage,filter='data')
    control_root=next(p.parent for p in control_stage.rglob('strata.py') if (p.parent/'python/bin/python3').exists())
    if (control_root/'VERSION').read_text().strip()!=control['version']:
        raise ValueError('Official Control VERSION differs from lock file')
    (output/'control').rename(WORK/'control-from-appimage')
    shutil.copytree(control_root,output/'control',symlinks=True)
    if not (output/'control/BUNDLE.json').exists():
        (output/'control/BUNDLE.json').write_text(json.dumps({'version':control['version']}))
    print('Official resource layout:',sorted(p.name for p in resources.iterdir()),flush=True)
    # Carry optional upstream engine payload, when shipped, without activating a wrong GPU engine.
    for name in ('engine-bundle','licenses'):
        if (resources/name).exists():shutil.copytree(resources/name,output/name,symlinks=True,dirs_exist_ok=True)
    source=WORK/'source';source.mkdir(exist_ok=True)
    archive=ROOT/lock['nativeHost']['archive']
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==lock['nativeHost']['sha256']
    with tarfile.open(archive) as t:t.extractall(source,filter='data')
    host=source/'app/host'
    shutil.copytree(host/'server',output/'host/server',dirs_exist_ok=True)
    run('python3',str(ROOT/'scripts/prepare_ui.py'),str(host),'--native')
    run('npm','ci','--ignore-scripts','--no-audit','--no-fund',cwd=host)
    run('npm','run','typecheck',cwd=host)
    run('npm','run','build','--','--base=/app/stratanas/',cwd=host)
    shutil.copytree(host/'dist',output/'host/dist',dirs_exist_ok=True)
    # The Windows desktop finds the user's Chrome/Edge. A NAS normally has neither,
    # so ship a private Chromium for the original browser/agent tools as well.
    browser_cache=WORK/'browsers'
    subprocess.run(['node',str(host/'node_modules/playwright-core/cli.js'),'install','chromium','--only-shell'],
                   env={**os.environ,'PLAYWRIGHT_BROWSERS_PATH':str(browser_cache)},check=True)
    chrome=next(p for p in browser_cache.rglob('*') if p.is_file() and p.name in ('headless_shell','chrome-headless-shell'))
    browser=output/'browser'
    shutil.copytree(chrome.parent,browser/'chrome',symlinks=True,dirs_exist_ok=True)
    (browser/'chrome/chrome').symlink_to(chrome.name)
    library=browser/'lib';library.mkdir(parents=True,exist_ok=True)
    # Keep glibc and its loader from fnOS. Copy other linked libraries privately,
    # recursively, from the Ubuntu 22.04 build baseline (glibc 2.35).
    queue=[browser/'chrome/chrome'];seen=set();packages=set()
    # NSS loads its crypto providers through dlopen: ldd(chrome) alone omits them.
    for name in ('libsoftokn3.so','libfreebl3.so','libfreeblpriv3.so','libnssckbi.so'):
        provider=next(Path('/usr/lib/x86_64-linux-gnu').rglob(name),None)
        if provider is None:raise FileNotFoundError('Missing NSS provider: '+name)
        shutil.copy2(provider,library/name);queue.append(library/name)
    excluded=re.compile(r'^(?:libc\.so|libm\.so|libpthread\.so|libdl\.so|librt\.so|libresolv\.so|ld-linux|linux-vdso)')
    while queue:
        binary=queue.pop()
        listing=subprocess.run(['ldd',str(binary)],capture_output=True,text=True).stdout
        if 'not found' in listing:raise RuntimeError('Missing browser libraries: '+listing)
        for raw in re.findall(r'=>\s+(/\S+)',listing):
            dependency=Path(raw)
            if dependency.name in seen or excluded.match(dependency.name):continue
            seen.add(dependency.name);shutil.copy2(dependency,library/dependency.name);queue.append(dependency)
            owner=subprocess.run(['dpkg-query','-S',str(dependency)],capture_output=True,text=True).stdout.split(': ')[0]
            if owner:packages.add(owner)
    licenses=browser/'licenses';licenses.mkdir(exist_ok=True)
    for package in packages:
        doc=Path('/usr/share/doc')/package.split(':')[0]/'copyright'
        if doc.exists():shutil.copy2(doc,licenses/(package.replace(':','_')+'.copyright'))
    (output/'bin').mkdir(exist_ok=True)
    wrapper=output/'bin/chromium'
    wrapper.write_text('#!/bin/sh\nset -eu\nbase=$(CDPATH= cd -- "$(dirname -- "$0")/../browser" && pwd)\nexport LD_LIBRARY_PATH="$base/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"\nif [ -n "${STRATA_BROWSER_LOG:-}" ]; then exec 2>>"$STRATA_BROWSER_LOG"; fi\nexec "$base/chrome/chrome" --disable-dev-shm-usage "$@"\n')
    wrapper.chmod(0o755)
    probe=output/'host/server/agent/browser-probe.mjs'
    text=probe.read_text();anchor='  const hit = browserCandidates(platform, env).find(c => exists(c.path));'
    assert text.count(anchor)==1
    probe.write_text(text.replace(anchor,"  const explicit=env.STRATA_BROWSER_PATH && exists(env.STRATA_BROWSER_PATH) ? {name:'Chromium',path:env.STRATA_BROWSER_PATH} : null;\n  const hit = explicit || browserCandidates(platform, env).find(c => exists(c.path));"))
    index=output/'host/server/index.mjs';text=index.read_text()
    old="return json(res, 200, { path: p });"
    assert text.count(old)==1
    index.write_text(text.replace(old,"return json(res, 200, { path: p, isDirectory: statSync(p).isDirectory() });"))
    app_ui=output/'host/server/app-ui.mjs';text=app_ui.read_text()
    message="The Strata app itself can't be updated in browser mode. Start Strata from its icon, without --browser, to update it."
    assert text.count(message)==1
    text=text.replace(message,'应用本体和 Control 通过飞牛应用中心更新，推理引擎可在线更新或导入官方签名包。').replace("canQuit: mode === 'browser'","canQuit: false")
    app_ui.write_text(text)
    run('python3',str(ROOT/'scripts/build_gpu_runtime.py'),str(WORK),str(output))
    run('python3',str(ROOT/'scripts/build_abi_runtime.py'),str(WORK),str(output))
    shutil.copytree(ROOT/'native/compat',output/'compat',dirs_exist_ok=True)
    from native_updates import apply_managed_updates
    apply_managed_updates(output)
    from native_paths import apply_file_policy
    apply_file_policy(output)
    control_host=output/'host/server/control-runtime.mjs';text=control_host.read_text()
    before='\n  return result;\n'
    assert text.count(before)==1
    text=text.replace(before,"\n  if(env.STRATA_FNOS_COMPAT && existsSync(join(env.STRATA_FNOS_COMPAT,'sitecustomize.py'))) result.PYTHONPATH=env.STRATA_FNOS_COMPAT;"+before)
    control_host.write_text(text)
    version=subprocess.check_output([str(output/'node/node'),'--version'],text=True).strip()
    python=subprocess.check_output([str(output/'control/python/bin/python3'),'--version'],text=True).strip()
    (output/'native-runtime-manifest.json').write_text(json.dumps({'upstream':lock['nativeHost']['version'],'hostCommit':lock['nativeHost']['commit'],'control':control['version'],'controlSha256':control['sha256'],'appImageSha256':SHA,'node':version,'python':python,'arch':'x86_64','uiBase':'/app/stratanas/','realEngine':True},indent=2))
    destination=ROOT/'native-runtime.tar.gz'
    with tarfile.open(destination,'w:gz',compresslevel=6) as t:
        for item in output.iterdir():t.add(item,arcname=item.name)
    digest=hashlib.sha256(destination.read_bytes()).hexdigest()
    (ROOT/'native-runtime.sha256').write_text(digest+'\n')
    print('Native offline runtime:',destination.stat().st_size,digest,flush=True)

if __name__=='__main__':main()
