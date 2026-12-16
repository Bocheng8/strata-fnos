"""Keep native fnOS updates on the signed FPK path."""
import json

MESSAGE='应用本体和 Control 通过飞牛应用中心更新，推理引擎请手动导入官方签名包。'


def patch(path, before, after):
    text=path.read_text(encoding='utf-8')
    if text.count(before)!=1:
        raise ValueError(f'Unexpected upstream source in {path}: {before}')
    path.write_text(text.replace(before,after),encoding='utf-8')


def apply_managed_updates(runtime):
    host=runtime/'host/server'
    message=json.dumps(MESSAGE,ensure_ascii=False)
    state=f"{{status:'unavailable',canInstall:false,message:{message}}}"
    index=host/'index.mjs'
    patch(index,"  if (path === '/api/updates/check' && method === 'GET' && control?.updateCheck)",
          f"  if (path === '/api/updates/check' && method === 'GET') return json(res, 200, {{checkedAt:new Date().toISOString(),strata:{{...{state},installedVersion:process.env.STRATA_APP_VERSION}},engine:{state}}});\n  if (path === '/api/updates/check' && method === 'GET' && control?.updateCheck)")
    patch(index,"  if (path === '/api/engine/first-run' && method === 'GET') {",
          f"  if (path === '/api/engine/first-run' && method === 'GET') return json(res, 200, {{status:'unavailable',gpus:[],message:{message}}});\n  if (path === '/api/engine/first-run' && method === 'GET') {{")
    # Reject before native job creation, including calls from a cached frontend.
    patch(index,"return json(res,202,native.operation(body.kind,body.args));}",
          f"if(['update-engine','update-strata'].includes(body.kind))return error(res,403,{message});return json(res,202,native.operation(body.kind,body.args));}}")
    patch(host/'control-runtime.mjs',"    const result = await base(args, options);",
          f"    if(args[0]==='update')throw new Error({message});\n    const result = await base(args, options);")
    # Only the FPK's Control is used; settings and engines stay in their data directory.
    control_host=host/'control-runtime.mjs'
    patch(control_host,"...(updated ? [updated] : [])", "")
    engine_step=host/'engine-step.mjs'
    check_feed='      let report = null;'
    patch(engine_step,check_feed,"""      if (usable) {
        set({ state: 'current', percent: 100, message: '继续使用本机已安装的推理引擎。' });
      } else {
        note = '请在模型页导入适合当前设备的官方签名推理引擎。';
        set({ state: 'failed', error: note, message: note });
      }
      return { ...part };
"""+check_feed)
    # Also guard direct Control subprocesses reached from within model setup.
    updater=runtime/'control/strata_control/updater.py'
    for line in (
        'def run_update(ctx: Context, *, engine: bool = True, control: bool = True, app: bool = False, want_engine: bool = False) -> dict:',
        'def update_engine(ctx: Context, feed: feedmod.Feed, state: State) -> dict:',
        'def update_control(ctx: Context, feed: feedmod.Feed, state: State) -> dict:',
    ):
        # A wrapper keeps the upstream function's docstring and implementation intact.
        name=line.split('(')[0].split()[-1]
        patch(updater,line,line.replace('def '+name+'(','def _upstream_'+name+'('))
        with updater.open('a',encoding='utf-8') as file:
            file.write(f'\n\ndef {name}(*args, **kwargs):\n    raise RuntimeError({message})\n')
    setup=runtime/'control/setup.py'
    for name in ('get_prebuilt','get_prebuilt_hip'):
        text=setup.read_text(encoding='utf-8')
        head=next(line for line in text.splitlines() if line.startswith(f'def {name}('))
        patch(setup,head,head.replace('def '+name+'(','def _upstream_'+name+'('))
        # Put the override before the main entry-point, so CLI and imported setup share it.
        marker='if __name__ == "__main__":'
        patch(setup,marker,f'def {name}(*args, **kwargs):\n    return None\n\n\n'+marker)
