"""Use a private GNU loader for verified engine packages; leave NAS libraries intact.

Imported only by this app's explicitly configured Control interpreter. Original
engine bytes and component signatures stay unchanged, including after updates.
"""
import os
from pathlib import Path
import subprocess

_runtime=Path(__file__).resolve().parents[1]
_library=_runtime/'abi/usr/lib/x86_64-linux-gnu'
_loader=_library/'ld-linux-x86-64.so.2'
_Popen=subprocess.Popen
_needs_abi=tuple(map(int,os.confstr('CS_GNU_LIBC_VERSION').split()[-1].split('.'))) < (2,39)

class NativeEnginePopen(_Popen):
    def __init__(self,args,*positional,**kwargs):
        if _needs_abi and isinstance(args,(list,tuple)) and args and not kwargs.get('shell') and not kwargs.get('executable') and _loader.is_file():
            candidate=Path(os.fsdecode(args[0]))
            # Control validates the signed component before starting it. This
            # launch adapter changes argv, never the executable or its manifest.
            try:
                binary=candidate.resolve(strict=True)
                package=binary.parent
                with binary.open('rb') as f:elf=f.read(4)==b'\x7fELF'
                if elf and (package/'engine-component.json').is_file():
                    env=kwargs.get('env') or os.environ
                    libs=[str(package),str(_library),env.get('LD_LIBRARY_PATH','')]
                    args=[str(_loader),'--library-path',':'.join(p for p in libs if p),'--argv0',str(candidate),*args]
            except (OSError,TypeError,ValueError):pass
        super().__init__(args,*positional,**kwargs)

subprocess.Popen=NativeEnginePopen
