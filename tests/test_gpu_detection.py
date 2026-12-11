import importlib.util
from pathlib import Path
import shutil
import unittest
import uuid

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('gpu_dependencies',ROOT/'docker/gpu_dependencies.py')
gpu=importlib.util.module_from_spec(spec)
spec.loader.exec_module(gpu)

class GpuDetectionTests(unittest.TestCase):
    def test_all_supported_vendors_are_discovered_without_selecting_only_the_first(self):
        root=ROOT/'.private'/uuid.uuid4().hex
        root.mkdir(parents=True)
        try:
            self.assertEqual(gpu.detect(root,root/'missing'),[])
            for i,vendor in enumerate(('0x8086','0x1002','0x10de','0x8086')):
                folder=root/f'card{i}'/'device'
                folder.mkdir(parents=True)
                (folder/'vendor').write_text(vendor)
            self.assertEqual(gpu.detect(root,root/'missing'),['amd','intel','nvidia'])
        finally: shutil.rmtree(root)
