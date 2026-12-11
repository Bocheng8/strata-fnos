"""A fixed, unprivileged loading page while GPU userspace dependencies are prepared."""
from http.server import BaseHTTPRequestHandler
from pathlib import Path
import os
import socket
import socketserver
import stat

path=Path('/gateway/app.sock')
if path.exists():
    if not stat.S_ISSOCK(path.lstat().st_mode) or path.lstat().st_uid!=os.getuid():
        raise RuntimeError('Gateway path is not an application-owned socket')
    with socket.socket(socket.AF_UNIX) as probe:
        try:probe.connect(str(path))
        except ConnectionRefusedError:path.unlink()
        else:raise RuntimeError('Another Strata gateway is running')

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body='''<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="5">
        <title>Strata</title><style>body{margin:0;display:grid;place-items:center;height:100vh;background:#f2f4f7;color:#222;font:16px system-ui}main{max-width:480px;padding:32px;text-align:center}</style>
        <main><h1>Strata</h1><p>正在准备运行环境…</p><p>首次启动会自动检查显卡并下载需要的运行库，完成后进入原版 Strata。</p></main>'''.encode()
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.end_headers();self.wfile.write(body)
    def log_message(self,*_):pass

with socketserver.UnixStreamServer(str(path),Handler) as server:
    path.chmod(0o666)
    server.serve_forever()
