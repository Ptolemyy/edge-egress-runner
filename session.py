"""A manually started, time-limited authenticated proxy session."""
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import urllib.request
import uuid
import zipfile

STATE = Path('.session')
ASSETS = [
    ('https://github.com/XTLS/Xray-core/releases/download/v26.3.27/Xray-linux-64.zip',
     'xray.zip', '23cd9af937744d97776ee35ecad4972cf4b2109d1e0fe6be9930467608f7c8ae'),
    ('https://github.com/cloudflare/cloudflared/releases/download/2026.9.3/cloudflared-linux-amd64',
     'cloudflared', '77e26d8d900e0b8469f416239d14b5f296525fdf79fee6f511ef55609e3fbac2'),
]


def prepare():
    ident = str(uuid.UUID(os.environ['VLESS_UUID']))
    ws_path = os.environ['WS_PATH']
    if not re.fullmatch(r'/[a-zA-Z0-9_-]{24,100}', ws_path):
        raise ValueError('WS_PATH must be a random path of at least 24 characters')
    duration = int(os.environ['DURATION_MINUTES'])
    if duration not in (60, 120, 240, 300):
        raise ValueError('Unsupported duration')
    STATE.mkdir(mode=0o700, exist_ok=True)
    for url, filename, expected in ASSETS:
        target = STATE / filename
        with urllib.request.urlopen(url, timeout=90) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != expected:
            raise RuntimeError(f'Checksum mismatch: {filename}')
        target.write_bytes(data)
    with zipfile.ZipFile(STATE / 'xray.zip') as archive:
        (STATE / 'xray').write_bytes(archive.read('xray'))
    for binary in ('xray', 'cloudflared'):
        (STATE / binary).chmod(0o700)
    config = {
        'log': {'loglevel': 'warning', 'access': 'none'},
        'inbounds': [{
            'listen': '127.0.0.1', 'port': 8080, 'protocol': 'vless',
            'settings': {'clients': [{'id': ident}], 'decryption': 'none'},
            'streamSettings': {'network': 'ws', 'wsSettings': {'path': ws_path}},
        }],
        'outbounds': [{'protocol': 'freedom', 'tag': 'internet'},
                      {'protocol': 'blackhole', 'tag': 'blocked'}],
        'routing': {'rules': [{'type': 'field', 'ip': [
            '0.0.0.0/8', '10.0.0.0/8', '100.64.0.0/10', '127.0.0.0/8',
            '169.254.0.0/16', '172.16.0.0/12', '192.168.0.0/16',
            '224.0.0.0/4', '::1/128', 'fc00::/7', 'fe80::/10',
        ], 'outboundTag': 'blocked'}]},
    }
    config_file = STATE / 'xray.json'
    config_file.write_text(json.dumps(config))
    config_file.chmod(0o600)
    with (STATE / 'xray.log').open('wb') as log:
        xray = subprocess.Popen([str((STATE / 'xray').resolve()), 'run', '-c',
                                 str(config_file.resolve())], stdout=log, stderr=log,
                                start_new_session=True)
    with (STATE / 'tunnel.log').open('wb') as log:
        tunnel = subprocess.Popen([str((STATE / 'cloudflared').resolve()), 'tunnel',
                                   '--no-autoupdate', '--url', 'http://127.0.0.1:8080',
                                   '--protocol', 'http2'], stdout=log, stderr=log,
                                  start_new_session=True)
    endpoint = None
    for _ in range(90):
        if xray.poll() is not None or tunnel.poll() is not None:
            raise RuntimeError('A service exited during startup')
        log_text = (STATE / 'tunnel.log').read_text(errors='replace')
        match = re.search(r'https://([a-z0-9-]+\.trycloudflare\.com)', log_text)
        if match and 'Registered tunnel connection' in log_text:
            endpoint = match[1]
            break
        time.sleep(2)
    if endpoint is None:
        raise RuntimeError('The temporary tunnel did not become ready in 180 seconds')
    started = int(time.time())
    metadata = {'server': endpoint, 'port': 443, 'started_at': started,
                'expires_at': started + duration * 60,
                'duration_minutes': duration, 'run_id': os.environ.get('GITHUB_RUN_ID')}
    Path('endpoint').mkdir(exist_ok=True)
    Path('endpoint/session.json').write_text(json.dumps(metadata, indent=2))
    (STATE / 'processes.json').write_text(json.dumps(
        {'pids': [xray.pid, tunnel.pid], 'expires_at': metadata['expires_at']}))
    print(f'Authenticated endpoint ready. Lifetime: {duration} minutes.', flush=True)


def hold():
    state = json.loads((STATE / 'processes.json').read_text())
    try:
        while time.time() < state['expires_at']:
            for pid in state['pids']:
                os.kill(pid, 0)
                stat_file = Path(f'/proc/{pid}/stat')
                if stat_file.exists() and stat_file.read_text().split()[2] == 'Z':
                    raise RuntimeError('A service terminated unexpectedly')
            time.sleep(min(15, max(0, state['expires_at'] - time.time())))
    finally:
        for pid in state['pids']:
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
    print('Session finished. The endpoint is now offline.')


if __name__ == '__main__':
    {'prepare': prepare, 'hold': hold}[sys.argv[1]]()
