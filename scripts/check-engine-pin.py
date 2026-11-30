#!/usr/bin/env python3
"""Check that workflows and kit fingerprints describe one engine release."""
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
manifest = json.loads((ROOT / 'vendor/boris-agent-kit/MANIFEST.json').read_text())
for name in ('ci', 'deploy-site', 'release-notarize'):
    workflow = (ROOT / f'.github/workflows/{name}.yml').read_text()
    refs = re.findall(r'repository: drawmeanelephant/boris\s+path: boris\s+ref: (\S+)', workflow)
    assert refs == [manifest['commit']], f'{name}: Boris ref must match MANIFEST.json'
release = (ROOT / '.github/workflows/release-notarize.yml').read_text()
assert f"ref: {manifest['oliver_commit']}" in release, 'release: Oliver ref must match MANIFEST.json'
assert manifest['compiler_id'] == 'boris/' + manifest['tag'].removeprefix('v')
assert manifest['commit'].startswith(manifest['vcs_revision'])
expected = ''.join(f"{b['sha256']}  {b['path']}\n" for b in manifest['binaries'])
assert (ROOT / 'vendor/boris-agent-kit/SHA256SUMS').read_text() == expected, 'SHA256SUMS must match MANIFEST.json'
print(f"engine pin OK: {manifest['tag']} ({manifest['vcs_revision']})")
