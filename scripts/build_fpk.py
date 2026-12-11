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
version = 0.2.29-1
display_name = Strata
desc = <p>Strata 桌面版的飞牛 NAS 适配。运行上游官方 Linux 桌面程序，通过 NAS 桌面小窗口访问聊天、模型管理、设置和工具功能；支持 OpenAI、Responses 及 Anthropic API 输出。</p><p>适用于 x86_64 飞牛，模型推理需要上游支持的显卡和足够的内存。此包为第三方适配，非 Strata 官方发行。</p>
changelog = <p>基于官方 Strata 0.2.29，增加飞牛 iframe 桌面入口、持久化模型和设置、自定义 API 端口及显卡设备映射。</p>
platform = x86
source = thirdparty
maintainer = Bocheng
distributor = Bocheng
desktop_uidir = ui
desktop_applaunchname = stratanas.main
install_dep_apps = docker,python312
os_min_version = 1.2.1102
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
    main = '''#!/bin/bash
set -u
case "${1:-}" in
start|stop) exit 0 ;;
status)
  curl --silent --fail --max-time 4 --unix-socket "$TRIM_APPDEST/app.sock" http://localhost/app/stratanas/health >/dev/null 2>&1 && exit 0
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
                      'gatewayPrefix':'/app/stratanas','gatewaySocket':'app.sock','url':'/app/stratanas/','allUsers':True}}},
      'wizard/install': [{'stepTitle':'Strata 设置','items':[
          {'type':'text','field':'wizard_api_port','label':'API 端口','initValue':'8787','rules':[
              {'required':True,'message':'请填写端口'},{'pattern':'^[0-9]{4,5}$','message':'请输入1024～65535的端口'}]},
          {'type':'select','field':'wizard_gpu','label':'显卡映射','initValue':'auto','options':[
              {'label':'自动检测','value':'auto'},{'label':'NVIDIA（需已配置容器驱动）','value':'nvidia'},
              {'label':'AMD（/dev/kfd）','value':'amd'},{'label':'Intel / 其他 DRI 显卡','value':'dri'},
              {'label':'不映射显卡（可查看界面，推理按上游硬件要求）','value':'none'}]},
          {'type':'tips','helpText':'运行原版 Strata 桌面，模型由用户自行选择下载。模型、聊天和工作目录保存在 stratanas-data 共享目录。API 默认开启并生成密钥，可在 Strata 的 Serving 页面查看。'}]}]
    }
    for name,data in files.items():
        (pack/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    shutil.copy2(ROOT/'scripts/configure_nas.py',pack/'app/configure_nas.py')
    shutil.copy2(ROOT/'LICENSE.upstream',pack/'app/LICENSE.upstream')
    # The installer callback writes the device-specific compose file before start.
    (pack/'app/docker/docker-compose.yaml').write_text('services:\n  strata:\n    image: ghcr.io/bocheng8/strata-fnos:0.2.29-fnos.1\n    container_name: stratanas-desktop\n    network_mode: host\n    environment:\n      STRATA_SHARE_PORT: \"${wizard_api_port:-8787}\"\n      STRATA_UI_PORT: \"0\"\n    volumes:\n      - \"${TRIM_DATA_SHARE_PATHS}:/data\"\n      - \"${TRIM_APPDEST}:/gateway\"\n',encoding='utf-8')
    icon = ROOT/'assets/strata.png'
    if not icon.exists(): raise FileNotFoundError('Official Strata icon missing; restore assets/strata.png before packaging')
    for target in ('ICON.PNG','ICON_256.PNG','app/ui/images/icon_64.png','app/ui/images/icon_256.png'):
        shutil.copy2(icon,pack/target)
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
