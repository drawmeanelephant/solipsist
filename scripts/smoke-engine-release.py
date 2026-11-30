#!/usr/bin/env python3
"""Probe a built Boris release in disposable projects, without publishing."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile
import time
import urllib.request
import urllib.error
from urllib.parse import urlsplit, parse_qs

parser = argparse.ArgumentParser(description=__doc__)
for flag in ('boris', 'editor', 'ui-dir', 'oliver'):
    parser.add_argument('--' + flag, required=True, type=Path)
args = parser.parse_args()
boris, editor, ui, oliver = (str(p.resolve()) for p in (args.boris, args.editor, args.ui_dir, args.oliver))


def run(argv, cwd, expected=0, source=None):
    result = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, input=source, timeout=60)
    assert result.returncode == expected, (argv, result.returncode, result.stdout, result.stderr)
    return result.stdout


def get(url, headers=None):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=3) as response:
        return response.read()


def wait_for(check):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        try:
            if check():
                return
        except (OSError, ValueError):
            pass
        time.sleep(0.1)
    raise AssertionError('timed out waiting for engine state')


with tempfile.TemporaryDirectory(prefix='solipsist-release-') as tmp:
    root = Path(tmp)
    info = json.loads(run([boris, '--build-info'], root))
    assert info['version'] == 'boris/2026.11.0', info
    run([boris, 'init'], root)
    run([boris, 'build', '--profile', 'boris.json'], root)
    run([boris, 'validate', '--profile', 'boris.json', '--report', 'validate.json'], root)
    assert json.loads((root / 'validate.json').read_text())['ok']
    run([boris, 'check', '--input', 'content', '--format', 'json', '--report', 'check.json'], root)
    assert json.loads((root / 'check.json').read_text())['schemaVersion'] == '0.2.0'
    run([boris, 'plan', '--profile', 'boris.json'], root)
    text = root / 'preview.md'
    text.write_text('# Compose preview\n\nHello **world**.\n')
    assert '<strong>world</strong>' in run([oliver, 'render', '--from', 'markdown', '--to', 'html'], root, source=text.read_text())

    with (root / 'watch.log').open('w+') as log:
        watch = subprocess.Popen([boris, 'watch', '--profile', 'boris.json', '--serve', '--port', '0', '--watch-json'], cwd=root, stdout=log, stderr=log)
        try:
            def helper_url():
                for line in (root / 'watch.log').read_text().splitlines():
                    try:
                        event = json.loads(line)
                    except ValueError:
                        continue
                    if event.get('event') == 'serve-started':
                        return event['helper']
                return None
            wait_for(helper_url)
            helper = helper_url()
            status = helper + 'status'
            wait_for(lambda: json.loads(get(status))['state'] == 'ok')
            try:
                get(status, {'Host': 'foreign.example'})
                raise AssertionError('foreign Host accepted')
            except urllib.error.HTTPError as error:
                assert error.code == 403
            page = root / 'content/index.md'
            original = page.read_text()
            page.write_text('---\nid: [broken\n---\nBroken\n')
            wait_for(lambda: json.loads(get(status))['state'] == 'failed')
            run([boris, 'validate', '--profile', 'boris.json', '--report', 'failure.json'], root, expected=1)
            assert not json.loads((root / 'failure.json').read_text())['ok']
            assert b'__boris-stale' in get(helper.replace('/__boris/', '/'))
            page.write_text(original)
            wait_for(lambda: json.loads(get(status))['state'] == 'ok')
        finally:
            watch.terminate()
            watch.wait(timeout=10)

    with (root / 'editor.log').open('w+') as log:
        host = subprocess.Popen([editor, str(root), '--boris', boris, '--ui-dir', ui, '--port', '0'], cwd=root, stdout=log, stderr=log)
        try:
            def launch_line():
                return re.search(r'BORIS_EDITOR_URL=(http://127\.0\.0\.1:\d+)/#token=([a-f0-9]{32})', (root / 'editor.log').read_text())
            wait_for(launch_line)
            match = launch_line()
            origin, token = match.groups()
            assert get(origin + '/')
            assert get(origin + '/api/version', {'x-boris-editor-token': token})
            preview = json.loads(get(origin + '/api/preview/state', {'x-boris-editor-token': token}))
            preview_url = preview['preview_url']
            assert get(preview_url)
            preview_token = parse_qs(urlsplit(preview_url).query)['token'][0]
            assert preview_token != token
            try:
                get(preview_url.replace(preview_token, token))
                raise AssertionError('API token authorized preview')
            except urllib.error.HTTPError as error:
                assert error.code == 403
            try:
                get(origin + '/api/version')
                raise AssertionError('unauthenticated API accepted')
            except urllib.error.HTTPError as error:
                assert error.code == 403
        finally:
            host.terminate()
            host.wait(timeout=10)
print('release smoke OK: init/build/validate/check/plan, Compose render, preview failure/recovery/Host, editor shell/API authentication')
