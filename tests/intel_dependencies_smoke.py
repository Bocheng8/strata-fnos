"""Validate Intel package installation in a CPU CI runner, not GPU inference."""
import ctypes
import json
from pathlib import Path
import runpy
module=runpy.run_path('/opt/fnos/gpu_dependencies.py')
module['main'].__globals__['detect']=lambda:['intel']
module['main']()
report=json.loads(Path('/data/dependencies/gpu-status.json').read_text())
assert report['status']=='ready',report
ctypes.CDLL('libze_loader.so.1')
print('Intel userspace packages and Level Zero loader installation: PASS (no GPU inference test)')
