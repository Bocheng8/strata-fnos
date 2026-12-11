"""Run inside the built container. No models or fake inference are used."""
import base64
import hashlib
import http.client
import json
import os
from pathlib import Path
import socket
import time
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, ProxyHandler

http=build_opener(ProxyHandler({}))
for _ in range(60):
    if Path('/data/runtime/ports.json').exists(): break
    time.sleep(1)
ports=json.loads(Path('/data/runtime/ports.json').read_text())
port=ports['host']
for attempt in range(180):
    try:
        ports=json.loads(Path('/data/runtime/ports.json').read_text())
        port=ports['host']
        with http.open(f'http://127.0.0.1:{port}/',timeout=3) as response:
            page=response.read()
            assert response.status==200
            assert b'strata-token' in page
        break
    except (OSError,URLError,AssertionError):
        if attempt==179: raise
        time.sleep(2)

with socket.socket(socket.AF_UNIX) as gateway:
    gateway.settimeout(10)
    gateway.connect('/gateway/app.sock')
    gateway.sendall(b'GET /app/stratanas/ HTTP/1.0\r\nHost: localhost\r\n\r\n')
    result=b''
    while block:=gateway.recv(65536):result+=block
    assert b'200 OK' in result and b'viewer.js' in result

# Exercise the browser's actual websocket upgrade, including the VNC greeting.
with socket.socket(socket.AF_UNIX) as gateway:
    gateway.settimeout(10)
    gateway.connect('/gateway/app.sock')
    key=base64.b64encode(os.urandom(16)).decode()
    gateway.sendall(('GET /app/stratanas/websockify HTTP/1.1\r\nHost: localhost\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: '+key+'\r\n\r\n').encode())
    response=gateway.recv(4096)
    assert b'101 Switching Protocols' in response,response
    while b'RFB ' not in response:
        block=gateway.recv(4096)
        assert block,'VNC backend closed before its protocol greeting'
        response+=block

api=ports['api']
# Enable sharing through the same public host route that the original Serving page uses.
state_file=Path('/data/state/data/state.json')
state=json.loads(state_file.read_text()) if state_file.exists() else {}
if not state.get('serving',{}).get('apiKey'):
    token=re.search(rb'name="strata-token" content="([^"]+)"',page).group(1).decode()
    request=Request(f'http://127.0.0.1:{port}/api/serving',method='PATCH',
        data=json.dumps({'generateKey':True}).encode(),
        headers={'Content-Type':'application/json','x-strata-token':token})
    with http.open(request,timeout=10) as response: assert response.status==200
token=re.search(rb'name="strata-token" content="([^"]+)"',page).group(1).decode()
request=Request(f'http://127.0.0.1:{port}/api/serving/share',method='POST',data=json.dumps({'enabled':True}).encode(),headers={'Content-Type':'application/json','x-strata-token':token})
with http.open(request,timeout=10) as response: assert response.status==200
time.sleep(1)
# Confirm actual model writes resolve into the authorized bind mount.
models_root=Path('/data/state/models')
assert models_root.resolve()==Path('/models').resolve()
model_marker=models_root/'.fnos-validation'
if model_marker.exists(): assert model_marker.read_text()=='authorized'
else: model_marker.write_text('authorized')
assert Path('/models/.fnos-validation').read_text()=='authorized'
request=Request(f'http://127.0.0.1:{port}/api/setup',headers={'x-strata-token':token})
with http.open(request,timeout=10) as response: setup=json.load(response)
assert Path(setup['app']['modelsDir']).resolve()==Path('/models').resolve(), 'Actual Strata model library is outside the authorized mount'
assert setup['app']['version']=='0.2.29',setup['app']['version']
try:
    http.open(f'http://127.0.0.1:{api}/v1/models',timeout=5)
    raise AssertionError('Missing API key was accepted')
except HTTPError as error:
    assert error.code==401,error.code
state=json.loads(Path('/data/state/data/state.json').read_text())
request=Request(f'http://127.0.0.1:{api}/v1/models',headers={'Authorization':'Bearer '+state['serving']['apiKey']})
with http.open(request,timeout=10) as response:
    models=json.load(response)
    assert models['object']=='list' and isinstance(models['data'],list)
fingerprint=hashlib.sha256(state['serving']['apiKey'].encode()).hexdigest()
record=Path('/data/runtime/test-key-sha256')
if record.exists(): assert record.read_text()==fingerprint,'API key changed after restart'
else: record.write_text(fingerprint)
marker=Path('/data/workspace/test-persistence.txt')
if marker.exists(): assert marker.read_text()=='retained','Workspace data changed after restart'
else: marker.write_text('retained')
print('Official Strata host, desktop gateway, websocket and authenticated NAS API: PASS')
time.sleep(15)  # Let the real WebKit window finish its first-run rendering before capturing it.
