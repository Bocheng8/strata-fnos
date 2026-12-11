"""Create an fnOS Docker application around the unmodified official Strata desktop."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]

def prepare():
    pack = ROOT/'pack'
    for path in ('cmd','config','wizard','app/docker','app/ui/images'):
        (pack/path).mkdir(parents=True, exist_ok=True)
    manifest = '''appname = stratanas
version = 0.2.29
display_name = Strata
desc = <p>Strata 桌面版的飞牛 NAS 适配。运行上游官方 Linux 桌面程序，通过 NAS 桌面小窗口访问聊天、模型管理、设置和工具功能；支持 OpenAI、Responses 及 Anthropic API 输出。首次使用提供图文轮播教程，设置中可重新查看教程及赞赏支持。</p><p>适用于 x86_64 飞牛，模型推理需要上游支持的显卡和足够的内存。此包为第三方适配，非 Strata 官方发行。</p>
changelog = <p>基于官方 Strata 0.2.29，增加飞牛 iframe 桌面入口、授权模型目录、原版 API、自动显卡设备映射、截图轮播教程和设置赞赏页。</p>
platform = x86
source = thirdparty
maintainer = strata
distributor = 伯承
desktop_uidir = ui
desktop_applaunchname = stratanas.main
install_dep_apps = docker,python312
os_min_version = 1.2.1102
disable_authorization_path = false
micro_app = true
checkport = false
ctl_stop = true
'''
    (pack/'manifest').write_bytes(manifest.encode())
    for name in ('install_init','upgrade_init','upgrade_callback','uninstall_init','uninstall_callback','config_init','config_callback'):
        (pack/'cmd'/name).write_bytes(b'#!/bin/bash\nexit 0\n')
    callback = '''#!/bin/bash
set -eu
export PATH=/var/apps/python312/target/bin:$PATH
python3 "$TRIM_APPDEST/configure_nas.py"
'''
    (pack/'cmd/install_callback').write_bytes(callback.encode())
    configuration_callback=callback+'''
if ! docker compose --project-name stratanas --project-directory "$TRIM_APPDEST/docker" up -d --force-recreate; then
  printf '%s\n' '模型目录授权已保存，但容器配置未应用；请在应用中心停止后重新启动 Strata。' > "${TRIM_TEMP_LOGFILE:-/dev/stderr}"
  exit 1
fi
'''
    (pack/'cmd/config_callback').write_bytes(configuration_callback.encode())
    (pack/'cmd/upgrade_callback').write_bytes(callback.encode())
    main = '''#!/bin/bash
set -u
case "${1:-}" in
start|stop) exit 0 ;;
status)
  if docker inspect stratanas-desktop 2>/dev/null | grep -q '"Status": "running"'; then exit 0; fi
  curl --silent --fail --max-time 4 --unix-socket "$TRIM_APPDEST/app.sock" http://localhost/app/stratanas/ >/dev/null 2>&1 && exit 0
  exit 3 ;;
*) exit 1 ;;
esac
'''
    (pack/'cmd/main').write_bytes(main.encode())
    files = {
      'config/privilege': {'defaults':{'run-as':'package'},'username':'stratanas','groupname':'stratanas'},
      'config/resource': {'docker-project':{'projects':[{'name':'stratanas','path':'docker'}]},
                         'data-share':{'shares':[{'name':'stratanas-data'}]}},
      'app/ui/config': {'.url':{'stratanas.main':{'title':'Strata','icon':'images/icon_{0}.png','type':'iframe','protocol':'',
                      'gatewayPrefix':'/app/stratanas','gatewaySocket':'app.sock','url':'/app/stratanas/','allUsers':False}}},

    }
    old_wizard = pack/'wizard/install'
    if old_wizard.exists(): old_wizard.unlink()
    for name,data in files.items():
        (pack/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    shutil.copy2(ROOT/'scripts/configure_nas.py',pack/'app/configure_nas.py')
    shutil.copy2(ROOT/'LICENSE.upstream',pack/'app/LICENSE.upstream')
    # The installer callback writes the device-specific compose file before start.
    (pack/'app/docker/docker-compose.yaml').write_text('services:\n  strata:\n    image: ghcr.io/bocheng8/strata-fnos:0.2.29\n    container_name: stratanas-desktop\n    network_mode: host\n    environment:\n      STRATA_SHARE_PORT: \"${wizard_api_port:-8787}\"\n      STRATA_UI_PORT: \"0\"\n      STRATA_REQUIRE_AUTHORIZATION: \"1\"\n      STRATA_MODEL_AUTHORIZED: \"0\"\n    volumes:\n      - \"${TRIM_DATA_SHARE_PATHS}:/data\"\n      - \"${TRIM_APPDEST}:/gateway\"\n',encoding='utf-8')
    icon = ROOT/'assets/strata.png'
    if not icon.exists(): raise FileNotFoundError('Official Strata icon missing; restore assets/strata.png before packaging')
    for target in ('ICON.PNG','ICON_256.PNG','app/ui/images/icon_64.png','app/ui/images/icon_256.png'):
        shutil.copy2(ROOT/'assets'/('strata-64.png' if target in ('ICON.PNG','app/ui/images/icon_64.png') else 'strata-256.png'),pack/target)
    return pack

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--fnpack',type=Path)
    parser.add_argument('--key',type=Path)
    parser.add_argument('--cert',type=Path)
    args=parser.parse_args()
    pack=prepare()
    if args.fnpack:
        command=[str(args.fnpack.resolve()),'build','--directory',str(pack)]
        command += ['--key',str(args.key.resolve()),'--cert',str(args.cert.resolve())] if args.key and args.cert else ['--nosign']
        subprocess.run(command,cwd=ROOT,check=True)
    print('fnOS sources prepared:',pack)
