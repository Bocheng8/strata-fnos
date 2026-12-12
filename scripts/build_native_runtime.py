"""Build an offline POSIX runtime from the hash-pinned official Linux distribution."""
import hashlib
import json
import shutil
import subprocess
import tarfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'.native-build'
URL='https://github.com/Niko1221/Strata/releases/download/v0.2.29/Strata-0.2.29-linux-x86_64.AppImage'
SHA='300b7f3008de8647ceecf46f265fe26804826bd53e0880660ad7e46c0ef66ddb'

def run(*args,cwd=WORK):
    subprocess.run(args,cwd=cwd,check=True)

def main():
    WORK.mkdir(exist_ok=True)
    image=WORK/'Strata.AppImage'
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
    print('Official resource layout:',sorted(p.name for p in resources.iterdir()),flush=True)
    # Carry optional upstream engine payload, when shipped, without activating a wrong GPU engine.
    for name in ('engine-bundle','licenses'):
        if (resources/name).exists():shutil.copytree(resources/name,output/name,symlinks=True,dirs_exist_ok=True)
    source=WORK/'source';source.mkdir(exist_ok=True)
    archive=ROOT/'vendor/strata-host-0.2.29.tar.gz'
    assert hashlib.sha256(archive.read_bytes()).hexdigest()=='901783445bbfa0bf794436ac8c1a0b920975c1b3fd0065b14ac3c86d3d28a9f6'
    with tarfile.open(archive) as t:t.extractall(source,filter='data')
    host=source/'app/host'
    run('python3',str(ROOT/'scripts/prepare_ui.py'),str(host),'--native')
    run('npm','ci','--ignore-scripts','--no-audit','--no-fund',cwd=host)
    run('npm','run','typecheck',cwd=host)
    run('npm','run','build','--','--base=/app/stratanas/',cwd=host)
    shutil.copytree(host/'dist',output/'host/dist',dirs_exist_ok=True)
    version=subprocess.check_output([str(output/'node/node'),'--version'],text=True).strip()
    python=subprocess.check_output([str(output/'control/python/bin/python3'),'--version'],text=True).strip()
    (output/'native-runtime-manifest.json').write_text(json.dumps({'upstream':'0.2.29','appImageSha256':SHA,'node':version,'python':python,'arch':'x86_64','uiBase':'/app/stratanas/','realEngine':True},indent=2))
    destination=ROOT/'native-runtime.tar.gz'
    with tarfile.open(destination,'w:gz',compresslevel=6) as t:
        for item in output.iterdir():t.add(item,arcname=item.name)
    digest=hashlib.sha256(destination.read_bytes()).hexdigest()
    (ROOT/'native-runtime.sha256').write_text(digest+'\n')
    print('Native offline runtime:',destination.stat().st_size,digest,flush=True)

if __name__=='__main__':main()
