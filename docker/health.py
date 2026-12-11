import os
import socket
from urllib.request import urlopen

with socket.socket(socket.AF_UNIX) as client:
    client.settimeout(5)
    client.connect('/gateway/app.sock')
    client.sendall(b'GET /app/stratanas/ HTTP/1.0\r\nHost: localhost\r\n\r\n')
    assert b'200 OK' in client.recv(1024)
with urlopen('http://127.0.0.1:'+os.environ.get('STRATA_HOST_PORT','47831')+'/', timeout=5) as response:
    assert response.status == 200
