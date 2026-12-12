"""Upload completed public artifacts to an existing draft, without signing keys."""
import hashlib
import json
import os
from pathlib import Path
import subprocess


def gh_json(*args):
    return json.loads(subprocess.check_output(['gh', 'api', *args], text=True))


repo = os.environ['GITHUB_REPOSITORY']
release_id = os.environ['RELEASE_ID']
release_path = f'repos/{repo}/releases/{release_id}'
release = gh_json(release_path)
print('Draft identity:', {key: release.get(key) for key in ['id', 'tag_name', 'draft']}, 'expected', os.environ['RELEASE_TAG'], flush=True)
assert release['draft'] and release['tag_name'] == os.environ['RELEASE_TAG']
files = ['stratanas.fpk', 'stratanas.fpk.sha256', 'Strata-native-materials.zip']
for filename in files:
    path = Path(filename)
    with path.open('rb') as stream:
        checksum = hashlib.sha256()
        for block in iter(lambda: stream.read(4194304), b''):
            checksum.update(block)
        digest = 'sha256:' + checksum.hexdigest()
    if filename == 'stratanas.fpk':
        assert digest == 'sha256:' + os.environ['PACKAGE_SHA256']
    existing = next((a for a in release['assets'] if a['name'] == filename), None)
    if existing and existing.get('digest') == digest and existing['size'] == path.stat().st_size:
        print('Already verified:', filename, flush=True)
        continue
    if existing:
        subprocess.run(['gh', 'api', '--method', 'DELETE', f"repos/{repo}/releases/assets/{existing['id']}"], check=True)
    uploaded = json.loads(subprocess.check_output([
        'curl', '--fail-with-body', '--silent', '--show-error',
        '--header', '@-',
        '--header', 'Content-Type: application/octet-stream',
        '--data-binary', '@' + filename,
        f'https://uploads.github.com/repos/{repo}/releases/{release_id}/assets?name={filename}'
    ], input=("Authorization: Bearer " + os.environ["GH_TOKEN"] + "\n").encode()))
    assert uploaded['state'] == 'uploaded'
    assert uploaded['size'] == path.stat().st_size
    assert uploaded['digest'] == digest
    print('Uploaded exact artifact:', filename, digest, flush=True)
