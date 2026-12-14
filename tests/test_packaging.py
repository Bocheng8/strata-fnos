import importlib.util
import io
import json
from pathlib import Path
import shutil
import socket
import tarfile
import unittest
import uuid

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('configure_nas',ROOT/'scripts/configure_nas.py')
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class PackagingTests(unittest.TestCase):
    def test_installer_creates_real_persistent_compose_with_custom_port(self):
        folder=ROOT/'.private'/uuid.uuid4().hex
        folder.mkdir(parents=True)
        try:
            with socket.socket() as probe:
                probe.bind(('127.0.0.1',0));port=probe.getsockname()[1]
            mode=module.configure({'TRIM_APPDEST':str(folder),'TRIM_DATA_SHARE_PATHS':'/nas/stratanas-data',
                'wizard_api_port':str(port),'wizard_gpu':'none','TRIM_UID':'1050','TRIM_GID':'1050'})
            self.assertEqual(mode,'none')
            compose=(folder/'docker/docker-compose.yaml').read_text()
            self.assertIn('stratanas-desktop',compose)
            self.assertIn('STRATA_UI_PORT: "0"',compose)
            self.assertIn('8787',(folder/'docker/.env').read_text())
            mode=module.configure({'TRIM_APPDEST':str(folder),'TRIM_DATA_SHARE_PATHS':'/nas/stratanas-data',
                'TRIM_DATA_ACCESSIBLE_PATHS':'/nas/models:/nas/existing-models'})
            compose=(folder/'docker/docker-compose.yaml').read_text()
            self.assertIn('/nas/models:/models',compose)
            self.assertIn('/nas/existing-models:/authorized/',compose)
            self.assertNotIn(':/vol',compose)
            mode=module.configure({'TRIM_APPDEST':str(folder),'TRIM_DATA_SHARE_PATHS':'/nas/stratanas-data'})
            self.assertNotIn('/nas/models:/models',(folder/'docker/docker-compose.yaml').read_text())
            self.assertIn('STRATA_MODEL_AUTHORIZED="0"',(folder/'docker/.env').read_text())
        finally:
            shutil.rmtree(folder)

    def test_fpk_is_signed_and_has_desktop_gateway_without_private_credentials(self):
        with tarfile.open(ROOT/'stratanas.fpk') as pack:
            self.assertIn('META-INF/signature.json',pack.getnames())
            manifest=pack.extractfile('manifest').read().decode()
            self.assertIn('maintainer',manifest)
            fields=dict(line.split('=',1) for line in manifest.splitlines() if '=' in line)
            fields={k.strip():v.strip() for k,v in fields.items()}
            self.assertEqual(fields['maintainer'],'strata')
            self.assertEqual(fields['distributor'],'伯承')
            self.assertEqual(fields['version'],'0.2.29-3')
            with tarfile.open(fileobj=io.BytesIO(pack.extractfile('app.tgz').read())) as app:
                names=app.getnames()
                self.assertFalse(any('.private' in x or x.endswith('.key') for x in names))
                config=next(x for x in names if x.endswith('ui/config'))
                entry=json.loads(app.extractfile(config).read())['.url']['stratanas.main']
                self.assertEqual(entry['type'],'iframe')
                self.assertEqual(entry['gatewayPrefix'],'/app/stratanas')
                self.assertEqual(entry['gatewaySocket'],'app.sock')
