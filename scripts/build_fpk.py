"""Create an offline native fnOS application; no container runtime is required."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]

def prepare():
    pack = ROOT/'pack-native'
    for path in ('cmd','config','app/native','app/public','app/ui/images'):
        (pack/path).mkdir(parents=True, exist_ok=True)
    manifest = '''appname = stratanas
version = 0.2.44-1
display_name = Strata
desc = <p>Strata 桌面版的飞牛 NAS 适配。原生运行上游官方 Strata 引擎与界面，无需 Docker，通过 NAS 桌面小窗口访问聊天、模型管理、设置和工具功能；支持 OpenAI、Responses 及 Anthropic API 输出。首次使用提供图文教程，设置中可重新查看教程。</p><p>适用于 x86_64 飞牛，模型推理需要上游支持的显卡和足够的内存。此包为第三方适配，非 Strata 官方发行。</p>
changelog = <p>修复已认证用户通过旧版目录浏览接口访问未授权 NAS 路径的问题。目录浏览、模型检查、模型导入、工作区预览和文件下载统一校验授权根目录与真实路径，拦截路径穿越、编码绕过、目录前缀伪装及越权符号链接。</p><p>目录列表仅展示已授权目录和应用工作目录；模型文件按实际打开的文件句柄再次检查，旧版保存的越权引用不再用于文件读取。新增对应回归测试并保留历史功能检查。Strata 本体为 0.2.44，Control 为 0.1.96。</p>
platform = x86
source = thirdparty
maintainer = strata
distributor = 伯承
desktop_uidir = ui
desktop_applaunchname = stratanas.main
os_min_version = 1.2.1102
disable_authorization_path = false
micro_app = true
checkport = false
ctl_stop = true
'''
    (pack/'manifest').write_bytes(manifest.encode())
    for name in ('install_init','upgrade_init','upgrade_callback','uninstall_init','uninstall_callback','config_init','config_callback'):
        (pack/'cmd'/name).write_bytes(b'#!/bin/bash\nexit 0\n')
    callback = '#!/bin/sh\nset -eu\nexec /bin/sh "$TRIM_APPDEST/native/setup.sh"\n'
    for name in ('install_callback','upgrade_callback'):
        (pack/'cmd'/name).write_bytes(callback.encode())
    (pack/'cmd/config_callback').write_bytes(b'#!/bin/sh\nset -eu\nexec /bin/sh "$TRIM_APPDEST/native/main.sh" configure\n')
    (pack/'cmd/main').write_bytes(b'#!/bin/sh\nset -eu\nexec /bin/sh "$TRIM_APPDEST/native/main.sh" "${1:-}"\n')
    (pack/'cmd/uninstall_init').write_bytes(b'#!/bin/sh\n/bin/sh "$TRIM_APPDEST/native/main.sh" stop\n')
    files = {
      'config/privilege': {'defaults':{'run-as':'package'},'username':'stratanas','groupname':'stratanas','join-groups':['video','render']},
      'config/resource': {'data-share':{'shares':[{'name':'stratanas-data'}]}},
      'app/ui/config': {'.url':{'stratanas.main':{'title':'Strata','icon':'images/icon_{0}.png','type':'iframe','protocol':'',
                      'gatewayPrefix':'/app/stratanas','gatewaySocket':'app.sock','url':'/app/stratanas/','allUsers':False,'feature':{'app':{'pageOrientation':'auto','desktopMode':'auto'}}}}},

    }
    old_wizard = pack/'wizard/install'
    if old_wizard.exists(): old_wizard.unlink()
    for name,data in files.items():
        (pack/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    for name in ('config.mjs','cli.mjs','service.mjs','path-policy.mjs','files.mjs','mirrors.mjs','ads.mjs','gpu.mjs','setup.sh','main.sh'):
        shutil.copy2(ROOT/'native'/name,pack/'app/native'/name)
    shutil.copytree(ROOT/'native/public',pack/'app/public',dirs_exist_ok=True)
    shutil.copytree(ROOT/'ui/public',pack/'app/public/fnos',dirs_exist_ok=True)
    shutil.copy2(ROOT/'native/guide.json',pack/'app/public/fnos/guide.json')
    for name in ('experience.js','fnos-sdk.js'):
        shutil.copy2(ROOT/'viewer'/name,pack/'app/public'/name)
    shutil.copy2(ROOT/'viewer/fnos-sdk.js',pack/'app/public/fnos/fnos-sdk.js')
    (pack/'app/public/fnos/native-prefix.js').write_text('\n'.join((ROOT/'ui'/n).read_text(encoding='utf-8') for n in ('NativePrefix.js','Mirrors.js')),encoding='utf-8')
    for name in ('native-runtime.tar.gz','native-runtime.sha256','LICENSE.upstream'):
        shutil.copy2(ROOT/name,pack/'app'/name)
    for script in (pack/'cmd').iterdir():script.chmod(0o755)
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
