import os
import socket
import json
from pathlib import Path
from urllib.request import urlopen

with socket.socket(socket.AF_UNIX) as client:
    client.settimeout(5)
    client.connect('/gateway/app.sock')
    client.sendall(b'GET /app/stratanas/ HTTP/1.0\r\nHost: localhost\r\n\r\n')
    assert b'200 OK' in client.recv(1024)
permission=json.loads(Path('/data/runtime/viewer/permissions.json').read_text())
if not permission['required'] or permission['authorized']:
    ports=json.loads(Path('/data/runtime/ports.json').read_text())
    with urlopen('http://127.0.0.1:'+str(ports['host'])+'/', timeout=5) as response:
        assert response.status == 200
