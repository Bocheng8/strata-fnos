import json
from pathlib import Path
import socket
import time
import sys

for _ in range(60):
    permission=Path('/data/runtime/viewer/permissions.json')
    if permission.exists() and Path('/gateway/app.sock').exists():break
    time.sleep(1)
data=json.loads(permission.read_text())
if '--unwritable' in sys.argv:
    assert data['required'] and not data['authorized'] and data.get('error'),data
else:assert data=={'required':True,'authorized':False}
assert not Path('/data/state/models').exists(),'Model folder was created without authorization'
with socket.socket(socket.AF_UNIX) as client:
    client.settimeout(5)
    client.connect('/gateway/app.sock')
    client.sendall(b'GET /app/stratanas/viewer.js HTTP/1.0\r\nHost: localhost\r\n\r\n')
    data=b''
    while block:=client.recv(65536):data+=block
    assert b'200 OK' in data and '授权模型文件夹'.encode() in data
ports=json.loads(Path('/data/runtime/ports.json').read_text())
with socket.socket() as probe:
    assert probe.connect_ex(('127.0.0.1',ports['host']))!=0,'Desktop started before model authorization'
print('No authorization: desktop/downloads blocked, fnOS authorization screen available: PASS')
