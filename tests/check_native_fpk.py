"""Inspect the actual signed native artifact, including its nested executable modes."""
import hashlib
import json
from pathlib import Path
import sys
import tarfile

ROOT=Path(__file__).resolve().parents[1]
package=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'stratanas.fpk'
with tarfile.open(package) as outer:
    names=outer.getnames()
    assert 'META-INF/signature.json' in names
    checksums=json.load(outer.extractfile('META-INF/checksums.json'))
    for item in checksums['files']:
        digest=hashlib.sha256()
        with outer.extractfile(item['path']) as f:
            for block in iter(lambda:f.read(4*1024*1024),b''):digest.update(block)
        assert digest.hexdigest()==item['sha256'],item['path']
    fields={k.strip():v.strip() for line in outer.extractfile('manifest').read().decode().splitlines() if '=' in line for k,v in [line.split('=',1)]}
    assert fields['appname']=='stratanas' and fields['version']=='0.2.44-1'
    assert fields['maintainer']=='strata' and fields['distributor']=='伯承'
    assert 'install_dep_apps' not in fields
    resources=json.load(outer.extractfile('config/resource'));assert 'docker-project' not in resources
    privilege=json.load(outer.extractfile('config/privilege'));assert privilege['defaults']['run-as']=='package'
    for name in names:
        assert not name.endswith(('.key','.csr')) and '.private' not in name
    found=set();entry=None
    with tarfile.open(fileobj=outer.extractfile('app.tgz'),mode='r|gz') as app:
        for item in app:
            found.add(item.name)
            assert '/docker/' not in item.name and '.private' not in item.name and not item.name.endswith('.key')
            if item.name.endswith('ui/config'):
                entry=json.load(app.extractfile(item))['.url']['stratanas.main']
            if item.name.endswith('native-runtime.sha256'):
                assert app.extractfile(item).read().decode().strip()==(ROOT/'native-runtime.sha256').read_text().strip()
            if item.name.endswith('public/fnos/guide.json'):
                guide=app.extractfile(item).read().decode()
                assert '容器显卡支持' not in guide and '/authorized' not in guide
            if item.name.endswith('public/fnos/native-prefix.js'):
                bootstrap=app.extractfile(item).read().decode().replace('\r\n','\n')
                assert bootstrap.startswith((ROOT/'ui/NativePrefix.js').read_text(encoding='utf-8'))
    assert any(n.endswith('native-runtime.tar.gz') for n in found)
    assert any(n.endswith('native/gpu.mjs') for n in found)
    assert any(n.endswith('native/path-policy.mjs') for n in found)
    for banner in ('radiance.jpg','basalt.jpg'):
        assert any(n.endswith('fnos/promos/'+banner) for n in found)
    assert any(n.endswith('fnos/native-prefix.js') for n in found)
    assert entry['type']=='iframe' and entry['gatewaySocket']=='app.sock' and entry['gatewayPrefix']=='/app/stratanas'
with tarfile.open(ROOT/'native-runtime.tar.gz') as runtime:
    policy=runtime.extractfile('host/server/fnos-path-policy.mjs').read().decode().replace('\r\n','\n')
    assert policy==(ROOT/'native/path-policy.mjs').read_text(encoding='utf-8')
    for module in ('local-models.mjs','gguf.mjs','chat-files.mjs','folder-dialog.mjs','index.mjs','util.mjs'):
        assert b'fnos-path-policy.mjs' in runtime.extractfile('host/server/'+module).read(),module
    for name in ['node/node','control/python/bin/python3.12','bin/chromium','abi/usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2']:
        assert runtime.getmember(name).mode&0o111,name
    metadata=json.load(runtime.extractfile('native-runtime-manifest.json'))
    assert metadata['upstream']=='0.2.44' and metadata['control']=='0.1.96' and metadata['realEngine']
print('PASS: signed FPK checksums, native resources, package identity, iframe gateway, complete runtime and POSIX executable permissions')
