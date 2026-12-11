"""fnOS install callback. Generate only application-owned compose configuration."""
import os
from pathlib import Path, PurePosixPath
import socket
import json
import hashlib


def configure(env):
    destination = Path(env['TRIM_APPDEST'])
    data = env.get('TRIM_DATA_SHARE_PATHS', '').split(':')[0]
    if not data or not PurePosixPath(data).is_absolute():
        raise ValueError('未获得应用共享目录，无法保存模型和设置。')
    raw = '8787'
    if not raw.isascii() or not raw.isdecimal() or not 1024 <= int(raw) <= 65535:
        raise ValueError('API 端口必须为 1024～65535。')
    number = int(raw)
    if number in (47831, 5907, 6087):
        raise ValueError('API 端口与应用内部端口冲突，请选择其他端口。')
    # The existing process may own its API port while permissions are being edited.
    # Actual port availability is checked/selected inside the new container session.
    nvidia = Path('/dev/nvidiactl').exists()
    amd = Path('/dev/kfd').exists()
    dri = Path('/dev/dri').exists()
    mode = 'nvidia' if nvidia else 'amd' if amd else 'dri' if dri else 'none'
    # These roots come only from fnOS authorization, never a path supplied by the web page.
    roots = list(dict.fromkeys(p for p in env.get('TRIM_DATA_ACCESSIBLE_PATHS','').split(':') if p))
    if any(not PurePosixPath(p).is_absolute() or p=='/' or '\x00' in p for p in roots):
        raise ValueError('授权目录无效，请在应用设置中重新选择模型目录。')
    previous_file = destination/'docker/model-settings.json'
    previous = json.loads(previous_file.read_text()) if previous_file.exists() else {}
    preferred = previous.get('modelRoot')
    selected = preferred if preferred in roots else roots[0] if roots else None
    compose = '''services:
  strata:
    image: ghcr.io/bocheng8/strata-fnos:0.2.29
    container_name: stratanas-desktop
    network_mode: host
    stop_grace_period: 60s
    restart: unless-stopped
    shm_size: 1gb
    environment:
      PUID: ${STRATA_PUID}
      PGID: ${STRATA_PGID}
      STRATA_SHARE_PORT: ${STRATA_API_PORT}
      STRATA_UI_PORT: "0"
      STRATA_REQUIRE_AUTHORIZATION: "1"
      STRATA_MODEL_AUTHORIZED: ${STRATA_MODEL_AUTHORIZED}
      STRATA_MODELS_DIR: /data/state/models
      STRATA_MODEL_LIBRARY: /models
    volumes:
      - "${STRATA_DATA_DIR}:/data"
      - "${STRATA_APP_DIR}:/gateway"
'''
    for path in roots:
        target = '/authorized/'+hashlib.sha256(path.encode()).hexdigest()[:12]
        compose += '      - '+json.dumps(path.replace('$','$$')+':'+target,ensure_ascii=False)+'\n'
    if selected:
        compose += '      - '+json.dumps(selected.replace('$','$$')+':/models',ensure_ascii=False)+'\n'
    if nvidia:
        compose += '    runtime: nvidia\n    deploy:\n      resources:\n        reservations:\n          devices:\n            - driver: nvidia\n              count: all\n              capabilities: [gpu]\n'
    if amd or dri:
        compose += '    devices:\n'
        if dri: compose += '      - /dev/dri:/dev/dri\n'
        if amd: compose += '      - /dev/kfd:/dev/kfd\n'
    def quote(value):
        value = str(value)
        if any(x in value for x in ('\n', '\r', '\0')):
            raise ValueError('配置路径含无效字符。')
        return '"'+value.replace('\\','\\\\').replace('"','\\"').replace('$','\\$')+'"'
    uid = env.get('TRIM_UID') or '1000'
    gid = env.get('TRIM_GID') or '1000'
    if not uid.isdecimal() or int(uid) == 0: uid = '1000'
    if not gid.isdecimal() or int(gid) == 0: gid = '1000'
    values = {'STRATA_PUID': uid, 'STRATA_PGID': gid, 'STRATA_API_PORT': str(number),
              'STRATA_DATA_DIR': data, 'STRATA_APP_DIR': str(destination),
              'STRATA_MODEL_AUTHORIZED':'1' if selected else '0'}
    folder = destination/'docker'
    folder.mkdir(parents=True, exist_ok=True)
    (folder/'.env').write_text(''.join(k+'='+quote(v)+'\n' for k,v in values.items()), encoding='utf-8')
    (folder/'docker-compose.yaml').write_text(compose, encoding='utf-8')
    previous_file.write_text(json.dumps({'modelRoot':selected,'authorizedRoots':roots},ensure_ascii=False),encoding='utf-8')
    return mode


if __name__ == '__main__':
    try:
        print('Strata GPU profile:', configure(os.environ))
    except (ValueError, OSError) as error:
        message = str(error)
        if os.environ.get('TRIM_TEMP_LOGFILE'):
            Path(os.environ['TRIM_TEMP_LOGFILE']).write_text(message, encoding='utf-8')
        raise SystemExit(message)
