"""Overlay only the rebuilt, same-version frontend in the app-owned extracted runtime."""
from pathlib import Path
import shutil
import sys

app=Path(sys.argv[1]).resolve()
source=Path('/opt/strata-fnos-ui')
if not (source/'index.html').is_file(): raise RuntimeError('fnOS frontend is missing')
targets=[p for p in app.glob('**/host/dist') if (p/'index.html').is_file()]
if len(targets)!=1: raise RuntimeError('Official Strata frontend directory could not be identified safely')
target=targets[0].resolve()
if not target.is_relative_to(app): raise RuntimeError('Frontend must remain inside the app runtime')
shutil.copytree(source,target,dirs_exist_ok=True)
print('Strata 0.2.29 frontend: fnOS Settings tutorial and support enabled',flush=True)
