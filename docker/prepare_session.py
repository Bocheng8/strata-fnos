"""Prepare only this application's files; never rewrite an existing Strata profile."""
import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import stat
import subprocess

ROOT = Path(os.environ.get('STRATA_DATA_ROOT', '/data'))
runtime = ROOT/'runtime'
runtime.mkdir(parents=True, exist_ok=True)

# Container restarts retain /tmp, but process IDs are recycled in a new namespace.
# Probe the actual X socket instead of believing a stale .X99-lock PID.
xsock=Path('/tmp/.X11-unix/X99')
if xsock.exists():
    with socket.socket(socket.AF_UNIX) as probe:
        try: probe.connect(str(xsock))
        except ConnectionRefusedError:
            if xsock.lstat().st_uid!=os.getuid(): raise RuntimeError('Foreign X display socket')
            xsock.unlink()
        else: raise RuntimeError('X display :99 is already active')
xlock=Path('/tmp/.X99-lock')
if xlock.exists():
    if xlock.lstat().st_uid!=os.getuid() or not stat.S_ISREG(xlock.lstat().st_mode): raise RuntimeError('Foreign X display lock')
    xlock.unlink()

def port(name, default, optional=False):
    raw = (os.environ.get(name) or str(default)).strip()
    if not raw.isdecimal() or not (1024 <= int(raw) <= 65535 or optional and int(raw) == 0):
        raise ValueError(f'{name} must be a valid port')
    return int(raw)

api = port('STRATA_SHARE_PORT', 8787)
host = port('STRATA_HOST_PORT', 47831)
vnc = port('STRATA_VNC_PORT', 5907)
ws = port('STRATA_WS_PORT', 6087)
ui = port('STRATA_UI_PORT', 0, True)
ports = [api, host, vnc, ws]+([ui] if ui else [])
if len(set(ports)) != len(ports):
    raise ValueError('API, desktop host, VNC, websocket and web ports must differ')
def available(number):
    for candidate in range(number, min(number+100,65536)):
        if candidate in chosen: continue
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            try: probe.bind(('0.0.0.0',candidate))
            except OSError: continue
            chosen.add(candidate)
            return candidate
    raise ValueError('No available application port near '+str(number))
chosen=set()
api,host,vnc,ws = [available(n) for n in (api,host,vnc,ws)]
ui=available(ui) if ui else 0
(runtime/'ports.json').write_text(json.dumps({'api':api,'host':host,'vnc':vnc,'websocket':ws,'ui':ui}))

# An interrupted container must not leave a stale Unix socket that blocks the next start.
gateway = Path('/gateway/app.sock')
if gateway.exists() or gateway.is_symlink():
    info = gateway.lstat()
    if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid():
        raise ValueError('Gateway path is not an application-owned socket')
    with socket.socket(socket.AF_UNIX) as probe:
        probe.settimeout(1)
        try:
            probe.connect(str(gateway))
        except ConnectionRefusedError:
            gateway.unlink()
        else:
            raise ValueError('Another desktop gateway is already running')

# Do not pre-create state.json. Only Strata itself knows its complete first-run schema.
(ROOT/'state/data').mkdir(parents=True, exist_ok=True)

required=os.environ.get('STRATA_REQUIRE_AUTHORIZATION')=='1'
authorized=not required or os.environ.get('STRATA_MODEL_AUTHORIZED')=='1'
authorization_error=None
if authorized:
    library=Path(os.environ.get('STRATA_MODEL_LIBRARY','/data/models'))
    if not library.is_dir() or not os.access(library,os.R_OK|os.W_OK|os.X_OK):
        authorized=False
        authorization_error='模型目录不可读写，请检查授权目录和文件夹权限后重启应用。已有文件不会被移动或修改。'
if authorized:
    link=ROOT/'state/models'
    if link.exists() and not link.is_symlink():
        if any(link.iterdir()): raise ValueError('Existing model data requires an explicit migration; nothing was moved')
        link.rmdir()
    if not link.is_symlink(): link.symlink_to(library,target_is_directory=True)

prefs = ROOT/'home/.local/share/strata/shell-prefs.json'
prefs.parent.mkdir(parents=True, exist_ok=True)
previous = json.loads(prefs.read_text()) if prefs.exists() else {}
previous.update({'port': host, 'tray': False})
prefs.write_text(json.dumps(previous))

password_file = ROOT/'runtime/viewer-password'
if not password_file.exists():
    password_file.write_text(secrets.token_hex(4))
password = password_file.read_text().strip()
subprocess.run(['x11vnc', '-storepasswd', password, str(runtime/'vnc.pass')], check=True, capture_output=True)
viewer = runtime/'viewer'
viewer.mkdir(exist_ok=True)
for item in Path('/viewer').iterdir():
    target = viewer/item.name
    if not target.exists(): target.symlink_to(item)
(viewer/'session.json').write_text(json.dumps({'password': password}))
permission={'required':required,'authorized':authorized}
if authorization_error:permission['error']=authorization_error
(viewer/'permissions.json').write_text(json.dumps(permission))

access = ROOT/'access.txt'
if not access.exists():
    basic = secrets.token_urlsafe(24)
    hashed = subprocess.check_output(['openssl', 'passwd', '-6', basic], text=True).strip()
    (runtime/'htpasswd').write_text('strata:'+hashed+'\n')
    access.write_text('Desktop username: strata\nDesktop password: '+basic+'\nAPI key: open Serving in Strata.\n')
    access.chmod(0o600)

locations = '''
location = / { return 302 /app/stratanas/; }
location = /app/stratanas { return 302 /app/stratanas/; }
location = /app/stratanas/health { proxy_pass http://127.0.0.1:HOST/; }
location /app/stratanas/websockify {
    proxy_pass http://127.0.0.1:WS;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_read_timeout 86400s;
    proxy_buffering off;
}
location /app/stratanas/ {
    alias /data/runtime/viewer/;
    index index.html;
    add_header Cache-Control "no-store" always;
    add_header Content-Security-Policy "frame-ancestors 'self'" always;
}
'''.replace('WS', str(ws)).replace('HOST', str(host))
public = f'''server {{ listen 0.0.0.0:{ui}; auth_basic "Strata desktop";
auth_basic_user_file /data/runtime/htpasswd; {locations} }}''' if ui else ''
nginx = f'''pid /data/runtime/nginx/nginx.pid;
error_log /dev/stderr;
events {{ worker_connections 256; }}
http {{ include /etc/nginx/mime.types;
access_log /dev/stdout; sendfile on;
client_body_temp_path /data/runtime/nginx/body;
proxy_temp_path /data/runtime/nginx/proxy;
fastcgi_temp_path /data/runtime/nginx/fastcgi;
uwsgi_temp_path /data/runtime/nginx/uwsgi;
scgi_temp_path /data/runtime/nginx/scgi;
server {{ listen unix:/gateway/app.sock; if ($http_x_trim_isadmin = "false") {{ return 403; }} {locations} }}
{public}
}}'''
(runtime/'nginx.conf').write_text(nginx)

commands = {
    'xvfb': 'Xvfb :99 -screen 0 1920x1080x24 -nolisten tcp -ac',
    'openbox': '/opt/fnos/window-manager.sh',
    'vnc': f'x11vnc -display :99 -rfbport {vnc} -localhost -no6 -rfbauth /data/runtime/vnc.pass -forever -shared -repeat -xkb -noxdamage',
    'websocket': f'websockify --web=/usr/share/novnc 127.0.0.1:{ws} 127.0.0.1:{vnc}',
    'nginx': "/bin/bash -c 'umask 000; exec nginx -c /data/runtime/nginx.conf -g \"daemon off;\"'",
    'strata': '/opt/fnos/desktop.sh',
}
conf = '[supervisord]\nnodaemon=true\nlogfile=/data/runtime/logs/supervisord.log\npidfile=/data/runtime/supervisord.pid\n'
conf += f'environment=STRATA_SHARE_PORT="{api}",STRATA_HOST_PORT="{host}"\n'
if authorized:
    cache=str(library/'.cache')
    conf=conf.rstrip()+f',HF_HOME="{cache}/huggingface",HF_HUB_CACHE="{cache}/huggingface/hub",HUGGINGFACE_HUB_CACHE="{cache}/huggingface/hub",MODELSCOPE_CACHE="{cache}/modelscope",TORCH_HOME="{cache}/torch"\n'
for index, (name, command) in enumerate(commands.items()):
    conf += f'\n[program:{name}]\ncommand={command}\npriority={index+10}\nstopwaitsecs=45\nautorestart=true\nstartsecs=3\nstopasgroup=true\nkillasgroup=true\nstdout_logfile=/data/runtime/logs/{name}.log\nstderr_logfile=/data/runtime/logs/{name}.error.log\n'
(runtime/'supervisord.conf').write_text(conf)
