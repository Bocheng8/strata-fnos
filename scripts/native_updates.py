"""Keep native fnOS updates on the signed FPK path."""
import json

MESSAGE='Strata 本体和 Control 通过飞牛应用中心更新，推理引擎可在线下载更新或导入官方签名包。'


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
    original="return json(res, 200, await checkComponentUpdates({ control, appUpdater, appVersion: process.env.STRATA_APP_VERSION || null }));"
    patch(index,original,f"{{ const report=await checkComponentUpdates({{ control, appUpdater:null, appVersion:process.env.STRATA_APP_VERSION || null }});return json(res,200,{{...report,strata:{{...{state},installedVersion:process.env.STRATA_APP_VERSION}}}}); }}")
    # Reject before native job creation, including calls from a cached frontend.
    operation="return json(res,202,await native.operation(body.kind,body.args));}"
    patch(index,operation,
          f"if(body.kind==='update-strata')return error(res,403,{message});"+operation)
    patch(host/'control-runtime.mjs',"      const result = await base(args, options);",
          f"      if(args[0]==='update'&&!args.includes('--check')&&!args.includes('--no-control'))throw new Error({message});\n      const result = await base(args, options);")
    # Only the FPK's Control is used; settings and engines stay in their data directory.
    control_host=host/'control-runtime.mjs'
    patch(control_host,"...(updated ? [updated] : [])", "")
    # Keep upstream engine checks, signature validation and model-install acquisition.
    updater=runtime/'control/strata_control/updater.py'
    for line in (
        'def run_update(ctx: Context, *, engine: bool = True, control: bool = True, app: bool = False, want_engine: bool = False) -> dict:',
        'def update_control(ctx: Context, feed: feedmod.Feed, state: State) -> dict:',
    ):
        # A wrapper keeps the upstream function's docstring and implementation intact.
        name=line.split('(')[0].split()[-1]
        patch(updater,line,line.replace('def '+name+'(','def _upstream_'+name+'('))
        wrapper=f'\n\ndef {name}(*args, **kwargs):\n'
        if name=='run_update':
            wrapper+=f'    if kwargs.get("control", True) or kwargs.get("app", False):\n        raise RuntimeError({message})\n'
            wrapper+=f'    return _upstream_{name}(*args, **kwargs)\n'
        else:
            wrapper+=f'    raise RuntimeError({message})\n'
        with updater.open('a',encoding='utf-8') as file:
            file.write(wrapper)
