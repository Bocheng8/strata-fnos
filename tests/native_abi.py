"""Run the real released Intel engine on the older GNU build baseline, without a GPU."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

ROOT=Path(__file__).resolve().parents[1]
runtime=ROOT/'.native-build/runtime'
work=ROOT/'.native-build/engine-probe';work.mkdir(exist_ok=True)
evidence=ROOT/'evidence';evidence.mkdir(exist_ok=True)
lock=json.loads((ROOT/'upstream.lock.json').read_text())['nativeEngineProbe']
archive=work/'engine.tar.gz'
subprocess.run(['curl','-fL','--retry','4',lock['url'],'-o',str(archive)],check=True)
assert hashlib.sha256(archive.read_bytes()).hexdigest()==lock['sha256']
with tarfile.open(archive) as t:t.extractall(work/'engine',filter='data')
manifest=next((work/'engine').rglob('engine-component.json'))
package=json.loads(manifest.read_text());engine=manifest.parent/'strata'
assert engine.is_file(),str(list(manifest.parent.iterdir()))
loader=runtime/'abi/usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2'
lib=loader.parent
version=subprocess.check_output([str(loader),'--library-path',str(lib),str(runtime/'abi/usr/bin/getconf'),'GNU_LIBC_VERSION'],text=True).strip()
assert version.startswith('glibc 2.39'),version
import sitecustomize
assert subprocess.Popen is sitecustomize.NativeEnginePopen,'Native engine ABI adapter did not load'
env={**os.environ,'STRATA_DATA_DIR':str(work/'data'),'STRATA_COMPONENTS_DIR':str(work/'components'),
     'LD_LIBRARY_PATH':':'.join(str(runtime/'gpu/intel'/p) for p in ('usr/lib/x86_64-linux-gnu','usr/lib/x86_64-linux-gnu/intel-opencl','lib/x86_64-linux-gnu'))}
done=subprocess.run([str(engine),'--version'],env=env,capture_output=True,text=True,timeout=60)
assert done.returncode==0,(done.returncode,done.stdout,done.stderr)
assert str(done.args[0])==str(loader),done.args
assert '0.1.73' in done.stdout+done.stderr,(done.stdout,done.stderr)
# Verify process identity and stop behavior remain intact with the private loader.
dummy=work/'identity';dummy.mkdir(exist_ok=True)
shutil.copy2('/usr/bin/sleep',dummy/'sleep');(dummy/'engine-component.json').write_text('{"test":true}')
child=subprocess.Popen([str(dummy/'sleep'),'30'])
try:
    from strata_control import procs
    token=procs.start_token(child.pid);command=procs.command_line(child.pid)
    assert procs.is_same(child.pid,token,command)
    assert str(loader) in command and str(dummy/'sleep') in command,command
finally:child.terminate();child.wait(timeout=5)
record={'gnu':version,'engineVersion':lock['version'],'engineSha256':lock['sha256'],'versionOutput':done.stdout.strip(),'gpuInferenceTested':False,'privateLoader':True,'originalEngineUnmodified':True}
(evidence/'native-abi.json').write_text(json.dumps(record,indent=2))
print('PASS: actual signed-release Intel engine loads with private GNU libraries; original bytes, process identity and stop behavior preserved (no GPU inference)')
