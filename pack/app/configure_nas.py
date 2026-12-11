"""fnOS install callback. Generate only application-owned compose configuration."""
import os
from pathlib import Path, PurePosixPath
import socket


def configure(env):
    destination = Path(env['TRIM_APPDEST'])
    data = env.get('TRIM_DATA_SHARE_PATHS', '').split(':')[0]
    if not data or not PurePosixPath(data).is_absolute():
        raise ValueError('未获得应用共享目录，无法保存模型和设置。')
    raw = env.get('wizard_api_port') or '8787'
    if not raw.isascii() or not raw.isdecimal() or not 1024 <= int(raw) <= 65535:
        raise ValueError('API 端口必须为 1024～65535。')
    number = int(raw)
    if number in (47831, 5907, 6087):
        raise ValueError('API 端口与应用内部端口冲突，请选择其他端口。')
    with socket.socket() as probe:
        probe.bind(('0.0.0.0', number))
    mode = env.get('wizard_gpu') or 'auto'
    if mode == 'auto':
        mode = ('nvidia' if Path('/dev/nvidiactl').exists() else
                'amd' if Path('/dev/kfd').exists() else 'dri' if Path('/dev/dri').exists() else 'none')
    if mode not in ('nvidia', 'amd', 'dri', 'none'):
        raise ValueError('显卡类型无效。')
    compose = '''services:
  strata:
    image: ghcr.io/bocheng8/strata-fnos:0.2.29-fnos.1
    container_name: stratanas-desktop
    network_mode: host
    restart: unless-stopped
    shm_size: 1gb
    environment:
      PUID: ${STRATA_PUID}
      PGID: ${STRATA_PGID}
      STRATA_SHARE_PORT: ${STRATA_API_PORT}
      STRATA_UI_PORT: "0"
    volumes:
      - "${STRATA_DATA_DIR}:/data"
      - "${STRATA_APP_DIR}:/gateway"
'''
    if mode == 'nvidia':
        compose += '    gpus: all\n    runtime: nvidia\n'
    elif mode in ('amd', 'dri'):
        compose += '    devices:\n      - /dev/dri:/dev/dri\n'
        if mode == 'amd': compose += '      - /dev/kfd:/dev/kfd\n'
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
              'STRATA_DATA_DIR': data, 'STRATA_APP_DIR': str(destination)}
    folder = destination/'docker'
    folder.mkdir(parents=True, exist_ok=True)
    (folder/'.env').write_text(''.join(k+'='+quote(v)+'\n' for k,v in values.items()), encoding='utf-8')
    (folder/'docker-compose.yaml').write_text(compose, encoding='utf-8')
    return mode


if __name__ == '__main__':
    try:
        print('Strata GPU profile:', configure(os.environ))
    except (ValueError, OSError) as error:
        message = str(error)
        if os.environ.get('TRIM_TEMP_LOGFILE'):
            Path(os.environ['TRIM_TEMP_LOGFILE']).write_text(message, encoding='utf-8')
        raise SystemExit(message)
