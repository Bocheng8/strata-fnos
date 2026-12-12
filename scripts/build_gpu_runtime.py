"""Fetch signed Jammy user-space libraries into the app; never install NAS packages."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

def build(work,output):
    root=work/'gpu-apt';root.mkdir(exist_ok=True)
    for name in ('lists/partial','archives/partial'):(root/name).mkdir(parents=True,exist_ok=True)
    key=root/'intel.asc'
    subprocess.run(['curl','-fL','--retry','3','https://repositories.intel.com/gpu/intel-graphics.key','-o',str(key)],check=True)
    sources=root/'sources.list'
    sources.write_text('deb http://archive.ubuntu.com/ubuntu jammy main universe\ndeb http://archive.ubuntu.com/ubuntu jammy-updates main universe\n'+f'deb [arch=amd64 signed-by={key}] https://repositories.intel.com/gpu/ubuntu jammy unified\n')
    options=['-o',f'Dir::Etc::sourcelist={sources}','-o','Dir::Etc::sourceparts=-','-o',f'Dir::State::lists={root/"lists"}','-o','Debug::NoLocking=true']
    subprocess.run(['apt-get',*options,'update'],check=True)
    intel=['intel-opencl-icd','libze1','libze-intel-gpu1']
    deps=subprocess.check_output(['apt-cache',*options,'depends','--recurse','--no-recommends','--no-suggests','--no-conflicts','--no-breaks','--no-replaces','--no-enhances',*intel],text=True)
    packages=set(intel+['libnuma1','libgomp1','ocl-icd-libopencl1'])
    for line in deps.splitlines():
        if re.fullmatch(r'(?:lib|intel-)[a-zA-Z0-9+.-]+(?::amd64)?',line) and not line.startswith(('libc6','libc-bin','libc-dev','libgccjit')):packages.add(line)
    subprocess.run(['apt-get',*options,'download',*sorted(packages)],cwd=root/'archives',check=True)
    extracted=root/'extracted';extracted.mkdir(exist_ok=True)
    manifest=[]
    for deb in (root/'archives').glob('*.deb'):
        subprocess.run(['dpkg-deb','-x',str(deb),str(extracted)],check=True)
        manifest.append({'file':deb.name,'sha256':hashlib.sha256(deb.read_bytes()).hexdigest()})
    # Preserve the distribution directory layout; the service enables it only on Intel devices.
    import shutil
    target=output/'gpu/intel';target.mkdir(parents=True,exist_ok=True)
    for name in ('usr/lib','lib','usr/share/doc','etc/OpenCL'):
        if (extracted/name).exists():shutil.copytree(extracted/name,target/name,symlinks=True,dirs_exist_ok=True)
    (target/'packages.json').write_text(json.dumps(manifest,indent=2))
    # Generic engine dependencies needed by CUDA/HIP CPU helpers, privately scoped.
    base=output/'gpu/base';base.mkdir(parents=True,exist_ok=True)
    for pattern in ('libnuma.so*','libgomp.so*','libOpenCL.so*'):
        for folder in (extracted/'usr/lib/x86_64-linux-gnu',extracted/'lib/x86_64-linux-gnu'):
            for file in folder.glob(pattern):
                if file.is_file():shutil.copy2(file,base/file.name)
    print('Bundled signed Intel userspace packages:',len(manifest),flush=True)

if __name__=='__main__':
    import sys
    build(Path(sys.argv[1]),Path(sys.argv[2]))
