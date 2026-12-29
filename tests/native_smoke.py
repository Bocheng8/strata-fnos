"""Exercise the actual Linux runtime as an unprivileged fnOS package user."""
import http.client
import tarfile
import json
import os
from pathlib import Path
import re
import subprocess
import socket
import time

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'evidence/native';BASE.mkdir(parents=True,exist_ok=True)
APP=ROOT/'pack-native/app'
for n in ('etc','var','data','models','unauthorized'):(BASE/n).mkdir(exist_ok=True)
ENV={**os.environ,'TRIM_APPDEST':str(APP),'TRIM_PKGETC':str(BASE/'etc'),'TRIM_PKGVAR':str(BASE/'var'),'TRIM_DATA_SHARE_PATHS':str(BASE/'data'),'TRIM_DATA_ACCESSIBLE_PATHS':''}
def command(action,env=ENV):
    script=Path(env['TRIM_APPDEST'])/'native'/('setup.sh' if action=='setup' else 'main.sh')
    return subprocess.run(['/bin/sh',str(script)]+([] if action=='setup' else [action]),env=env,check=True)
class UnixConnection(http.client.HTTPConnection):
    def connect(self):
        import socket
        self.sock=socket.socket(socket.AF_UNIX);self.sock.settimeout(15);self.sock.connect(str(Path(ENV['TRIM_APPDEST'])/'app.sock'))
def request(route='/',method='GET',body=None,headers=None):
    c=UnixConnection('localhost');h={'Host':'nas.test',**(headers or {})}
    if body is not None:body=json.dumps(body);h['Content-Type']='application/json'
    c.request(method,'/app/stratanas'+route,body,h);r=c.getresponse();data=r.read();status=r.status;c.close();return status,data
def ready():
    for _ in range(120):
        status,body=request('/api/setup')
        try:
            parsed=json.loads(body)
            if status==200 and 'app' in parsed:return parsed
        except ValueError:pass
        time.sleep(1)
    raise AssertionError('Original host did not start; inspect evidence/native/var/logs/host.log')

assert os.getuid()!=0,'Lifecycle tests must not run as root'
assert 'docker-project' not in json.loads((ROOT/'pack-native/config/resource').read_text())
assert 'install_dep_apps' not in (ROOT/'pack-native/manifest').read_text()
assert subprocess.run(['/bin/sh',str(APP/'native/main.sh'),'status'],env=ENV).returncode==3
command('stop');assert not (BASE/'var/native-runtime.path').exists(),'Status/stop unexpectedly extracted the runtime'
start=time.monotonic();command('setup');command('start');assert time.monotonic()-start<60,'Offline install/start exceeded 60 seconds'
assert request('/native/health')[0]==200
pid=json.loads(request('/native/health')[1])['pid'];command('start');assert json.loads(request('/native/health')[1])['pid']==pid
assert json.loads(request('/permissions.json')[1])['authorized'] is False
assert b'authorize.js' in request()[1]
assert request('/',headers={'Origin':'https://evil.example','Sec-Fetch-Site':'cross-site'})[0]==403
assert request('/',headers={'Host':'local-gateway','Origin':'https://nas.example:5666','Sec-Fetch-Site':'same-origin','X-Trim-Userid':'1000','X-Trim-Isadmin':'true'})[0]==200
ENV['TRIM_DATA_ACCESSIBLE_PATHS']=str(BASE/'models')
previous_key=None
previous_fpk=os.environ.get('STRATA_PREVIOUS_FPK')
if previous_fpk:
    command('stop')
    previous_app=BASE/'previous-app'
    previous_app.mkdir()
    with tarfile.open(previous_fpk) as outer, tarfile.open(fileobj=outer.extractfile('app.tgz'),mode='r:gz') as inner:
        inner.extractall(previous_app,filter='data')
    ENV['TRIM_APPDEST']=str(previous_app)
    command('setup');command('start')
    previous=ready()
    assert previous['app']['version']=='0.2.29'
    old_page=request()[1]
    old_token=re.search(rb'name="strata-token" content="([^"]+)"',old_page).group(1).decode()
    h={'x-strata-token':old_token,'Origin':'http://nas.test','Sec-Fetch-Site':'same-origin'}
    assert request('/api/serving','PATCH',{'generateKey':True},h)[0]==200
    previous_key=json.loads((BASE/'data/state/data/state.json').read_text())['serving']['apiKey']
    (BASE/'models/.upgrade-model').write_text('model preserved')
    (BASE/'data/workspace/.upgrade-workspace').write_text('workspace preserved')
    command('stop')
    ENV['TRIM_APPDEST']=str(APP)
    subprocess.run(['/bin/sh',str(ROOT/'pack-native/cmd/upgrade_callback')],env=ENV,check=True)
    command('start')
command('configure');setup=ready()
if previous_key:
    assert json.loads((BASE/'data/state/data/state.json').read_text())['serving']['apiKey']==previous_key
    assert (BASE/'models/.upgrade-model').read_text()=='model preserved'
    assert (BASE/'data/workspace/.upgrade-workspace').read_text()=='workspace preserved'
    print('PASS: in-place signed 0.2.29-1 to 0.2.44 upgrade; API key, authorized models and workspace retained')

assert Path(setup['app']['modelsDir']).resolve()==(BASE/'models').resolve(),setup['app']
assert setup['app']['version']=='0.2.44'
page=request()[1];token=re.search(rb'name="strata-token" content="([^"]+)"',page).group(1).decode()
assert b'/app/stratanas/assets/' in page and b'native-prefix.js' in page
gateway={'Host':'local-gateway','Origin':'http://nas.test:5666','X-Trim-Userid':'1000','X-Trim-Isadmin':'true'}
assets=re.findall(rb'(?:src|href)="/app/stratanas(/assets/[^"]+)"',page)
for ext,mime in [(b'.js','javascript'),(b'.css','text/css')]:
    route=next(a.decode() for a in assets if a.endswith(ext))
    for method in ['GET','HEAD']:
        c=UnixConnection('localhost')
        c.request(method,'/app/stratanas'+route+'?v=1',headers=gateway)
        r=c.getresponse();body=r.read();c.close()
        assert r.status==200 and mime in r.getheader('Content-Type'),(route,r.status)
        assert bool(body)==(method=='GET') and b'<html' not in body[:100]
    assert request(route,headers={**gateway,'X-Trim-Isadmin':'false'})[0]==403
assert request('/assets/missing.js',headers=gateway)[0]==404
assert request('/api/setup',headers=gateway)[0]==403
assert request('/api/setup',headers={**gateway,'Referer':'http://nas.test:5666/app/stratanas/'})[0]==200
print('PASS: gateway JS/CSS GET and HEAD, rewritten Host, no Fetch Metadata, protected API')
h={'x-strata-token':token,'Origin':'http://nas.test','Sec-Fetch-Site':'same-origin'}
assert request('/api/serving','PATCH',{'generateKey':True},{'Origin':'http://nas.test','Sec-Fetch-Site':'same-origin'})[0]==403,'Host launch token guard was bypassed'
assert request('/api/serving','PATCH',{'generateKey':True},h)[0]==200
status,body=request('/api/native/operations','POST',{'kind':'update-strata'},h)
assert status==403 and '飞牛应用中心' in body.decode(),(status,body)
assert request('/api/engine/from-file','POST',{}, {**h,'x-file-name':'control.exe'})[0]==400

# Every old route stays constrained when called directly, without using the picker.
from urllib.parse import quote
legacy='/api/local-models/browse'
status,body=request(legacy+'?directory='+quote(str(BASE/'models')),headers=h)
assert status==200,(status,body)
listing=json.loads(body)
assert listing['parent'] is None and all(str(BASE/'models') in entry['path'] for entry in listing['shortcuts'])
assert all('/home' not in entry['name'].lower() for entry in listing['shortcuts'])
for directory in ('/','/etc','/etc/ssh','/tmp','/volume-fake/share',str(BASE/'data'),str(BASE/'unauthorized'),str(BASE/'models')+'/../unauthorized',str(BASE/'models')+'/%2e%2e%2funauthorized',str(BASE/'models')+'/%252e%252e%252funauthorized'):
    for suffix in ('?directory='+quote(directory,safe=''), '?directory='+quote(str(BASE/'models'),safe='')+'&directory='+quote(directory,safe='')):
        status,body=request(legacy+suffix,headers=h)
        assert status==403,(directory,status,body)
    for route,payload in (
        ('/api/local-models/inspect',{'path':directory}),
        ('/api/local-models',{'path':directory}),
        ('/api/native/local/preview',{'path':directory}),
        ('/api/native/files/scan',{'path':directory}),
        ('/api/native/files/verify',{'path':directory}),
        ('/api/native/operations',{'kind':'install','args':{'nested':{'gguf_files':[directory]}}}),
        ('/api/workspaces',{'path':directory}),
        ('/api/chat/folder',{'sessionId':'file-policy','path':directory}),
    ):
        status,body=request(route,'POST',payload,h)
        assert status==403,(route,directory,status,body)
    for route in ('/api/files/preview','/api/files/raw','/api/files/path','/api/workspace/file'):
        assert request(route+'?path='+quote(directory,safe=''),headers=h)[0]==403,(route,directory)
weight=BASE/'models/authorized.strata';weight.write_bytes(b'STRATA\x00\x01'+b'\x00'*24)
assert request('/api/local-models/inspect','POST',{'path':str(weight)},h)[0]==200
weight.unlink()
outside=BASE/'unauthorized';(outside/'secret.txt').write_text('HOST-ONLY-DO-NOT-EXPOSE')
escape=BASE/'models/escape';escape.symlink_to(outside,target_is_directory=True)
status,body=request(legacy+'?directory='+quote(str(escape),safe=''),headers=h)
assert status==403 and b'HOST-ONLY' not in body
assert all(entry['name']!='escape' for entry in json.loads(request(legacy+'?directory='+quote(str(BASE/'models'),safe=''),headers=h)[1])['entries'])
owned=BASE/'data/workspace';(owned/'allowed.txt').write_text('Authorized workspace text')
(owned/'escape').symlink_to(outside,target_is_directory=True)
status,body=request('/api/files/preview?path=allowed.txt',headers=h)
assert status==200 and json.loads(body)['text']=='Authorized workspace text',(status,body)
image_bytes=b'\x89PNG\r\n\x1a\n' + b'authorized-image-test'
(owned/'allowed.png').write_bytes(image_bytes)
status,body=request('/api/files/raw?path=allowed.png',headers=h)
assert status==200 and body==image_bytes,(status,body)
for route in ('/api/files/preview','/api/files/raw','/api/files/path','/api/workspace/file'):
    status,body=request(route+'?path=escape%2Fsecret.txt',headers=h)
    assert status==403 and b'HOST-ONLY' not in body,(route,status,body)
escape.unlink();(owned/'escape').unlink()
print('PASS: authenticated legacy browse/inspect/import/scan/file routes refuse system roots, encoding, traversal, duplicate parameters and symlink escape; granted model and workspace files remain readable')

fh={**gateway,'Referer':'http://nas.test:5666/app/stratanas/','X-Strata-Files':'1'}
assert request('/native/files')[0]==403
roots=json.loads(request('/native/files',headers=fh)[1])
assert str(BASE/'models') in [entry['path'] for entry in roots['entries']]
assert request('/native/files?path='+str(BASE/'unauthorized'),headers=fh)[0]==400
skill=BASE/'models/regression-skill';skill.mkdir(exist_ok=True)
(skill/'SKILL.md').write_text('---\nname: regression-skill\ndescription: Integration test skill\n---\nSay that the NAS skill was read.\n')
status,body=request('/api/skills/add','POST',{'path':str(skill)},h)
assert status==200,(status,body)
assert (BASE/'data/workspace/skills/regression-skill/SKILL.md').read_text()==(skill/'SKILL.md').read_text()
assert request('/api/skills/add','POST',{'path':str(skill)},h)[0]==400,'Duplicate skills must not overwrite existing files'
assert request('/api/workspaces/pick','POST',{'path':str(BASE/'models')},h)[0]==200
assert request('/api/workspaces/pick','POST',{'path':str(BASE/'unauthorized')},h)[0]==403
assert request('/api/skills/add','POST',{'path':str(BASE/'unauthorized')},h)[0]==403
link=skill/'outside';link.symlink_to(BASE/'unauthorized',target_is_directory=True)
assert request('/api/skills/add','POST',{'path':str(skill)},h)[0]==400
link.unlink()
ui_skill=BASE/'models/ui-skill';ui_skill.mkdir(exist_ok=True)
(ui_skill/'SKILL.md').write_text('---\nname: ui-skill\ndescription: Browser selected skill\n---\nUse the NAS skill.\n')
print('PASS: authorized NAS directory browser, workspace selection, actual skill import, duplicate and escaping symlink refusal')

assert request('/api/storage/models-directory','POST',{'directory':str(BASE/'unauthorized')},h)[0]==403
assert request('/api/native/directory','POST',{'directory':str(BASE/'unauthorized')},h)[0]==403
assert request('/api/serving/share','POST',{'enabled':True},h)[0]==200
ports=json.loads((BASE/'var/ports.json').read_text());state=json.loads((BASE/'data/state/data/state.json').read_text());key=state['serving']['apiKey']
time.sleep(1)
def api(headers):
    c=http.client.HTTPConnection('127.0.0.1',ports['api'],timeout=10);c.request('GET','/v1/models',headers=headers);r=c.getresponse();body=r.read();return r.status,body
assert api({})[0]==401
status,body=api({'Authorization':'Bearer '+key});assert status==200 and json.loads(body)['object']=='list'
assert (BASE/'data/state/models').resolve()==(BASE/'models').resolve()
(BASE/'models/.native-test').write_text('retained')
mh={**gateway,'Referer':'http://nas.test:5666/app/stratanas/','X-Strata-Mirrors':'1'}
mirror='/native/mirrors'
assert request(mirror)[0]==403
assert request(mirror,'POST',{'selected':'https://hf-mirror.com','custom':[]},mh)[0]==200
command('stop')
with socket.socket(socket.AF_UNIX) as stale:stale.bind(str(APP/'app.sock'))
command('start');ready();command('status')
assert json.loads(request(mirror,headers=mh)[1])['active']=='https://hf-mirror.com'
assert request(mirror,'POST',{'selected':'','custom':[]},mh)[0]==200
assert json.loads((BASE/'data/state/data/state.json').read_text())['serving']['apiKey']==key
assert (BASE/'models/.native-test').read_text()=='retained'
# Revoking authorization stops the host, without deleting authorized files or requesting a download.
ENV['TRIM_DATA_ACCESSIBLE_PATHS']='';command('configure')
for _ in range(100):
    if not json.loads(request('/permissions.json')[1]).get('authorized'):break
    time.sleep(.1)
assert not json.loads(request('/permissions.json')[1]).get('authorized')
assert (BASE/'models/.native-test').read_text()=='retained'
ENV['TRIM_DATA_ACCESSIBLE_PATHS']=str(BASE/'models');command('configure');ready()
(BASE/'env.json').write_text(json.dumps({k:v for k,v in ENV.items() if k.startswith('TRIM_')}))
print('PASS: native offline install/start/stop/restart, real host, authorization/revocation, original API authentication and persistence')
