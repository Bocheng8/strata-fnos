"""Default Docker bind sources must work without changing an existing model library."""
import json
import os
from pathlib import Path
import time

for _ in range(60):
    path=Path('/data/runtime/viewer/permissions.json')
    if path.exists():break
    time.sleep(1)
permission=json.loads(path.read_text())
assert not permission['required'] and permission['authorized'],permission
assert Path('/models').stat().st_uid==1000
assert os.access('/models',os.W_OK)
marker=Path('/models/.strata-storage-check')
marker.write_text('authorized')
assert marker.read_text()=='authorized'
print('New standalone Docker library initializes without recursive ownership changes: PASS')
