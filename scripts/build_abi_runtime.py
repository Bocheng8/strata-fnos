"""Extract private Ubuntu 24.04 ABI libraries, without installing system packages."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

def build(work,output):
    root=work/'abi-apt';root.mkdir(exist_ok=True)
    (root/'lists/partial').mkdir(parents=True,exist_ok=True)
    sources=root/'sources.list'
    sources.write_text('deb http://archive.ubuntu.com/ubuntu noble main\ndeb http://archive.ubuntu.com/ubuntu noble-updates main\ndeb http://security.ubuntu.com/ubuntu noble-security main\n')
    options=['-o',f'Dir::Etc::sourcelist={sources}','-o','Dir::Etc::sourceparts=-','-o',f'Dir::State::lists={root/"lists"}','-o','Debug::NoLocking=true']
    subprocess.run(['apt-get',*options,'update'],check=True)
    subprocess.run(['apt-get',*options,'download','libc6','libc-bin','libgcc-s1','libstdc++6'],cwd=root,check=True)
    target=output/'abi';target.mkdir(exist_ok=True)
    manifest=[]
    for deb in root.glob('*.deb'):
        subprocess.run(['dpkg-deb','-x',str(deb),str(target)],check=True)
        manifest.append({'file':deb.name,'sha256':hashlib.sha256(deb.read_bytes()).hexdigest()})
    (target/'packages.json').write_text(json.dumps(manifest,indent=2))
    print('Private GNU runtime packages:',len(manifest),flush=True)

if __name__=='__main__':
    import sys
    build(Path(sys.argv[1]),Path(sys.argv[2]))
