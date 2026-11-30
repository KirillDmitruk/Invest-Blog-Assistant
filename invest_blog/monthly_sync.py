"""Encrypt the aggregate monthly snapshots with the repository Actions key."""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
from threading import Lock
from time import monotonic

import requests

REPOSITORY = 'KirillDmitruk/Invest-Blog-Assistant'
SECRET_NAME = 'PULSE_MONTHLY_PORTFOLIO'
ROOT = Path(__file__).resolve().parents[1]


def upload_points(points):
    from nacl.public import PublicKey, SealedBox

    if not points:
        raise ValueError('Сначала нужен полный снимок портфеля.')
    payload = json.dumps({'version':1,'months':points}, ensure_ascii=False, sort_keys=True).encode()
    if len(payload) > 36_000:
        raise ValueError('Сводка превышает допустимый размер.')
    env = os.environ | {'GIT_TERMINAL_PROMPT':'0','GCM_INTERACTIVE':'Never'}
    try:
        remote = subprocess.run(['git','remote','get-url','origin'], cwd=ROOT,
                                capture_output=True, text=True, check=True, timeout=10).stdout.strip()
        if remote.rstrip('/').removesuffix('.git') != 'https://github.com/'+REPOSITORY:
            raise ValueError('Репозиторий для синхронизации не совпал.')
        credential = subprocess.run(['git','credential','fill'], cwd=ROOT, env=env, capture_output=True, text=True,
            input='protocol=https\nhost=github.com\npath='+REPOSITORY+'.git\n\n', check=True, timeout=15)
        fields = dict(line.split('=',1) for line in credential.stdout.splitlines() if '=' in line)
        token = fields.get('password')
        if not token:
            raise ValueError('Для синхронизации нужен вход в GitHub.')
        url = 'https://api.github.com/repos/'+REPOSITORY+'/actions/secrets/'
        headers = {'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json'}
        with requests.Session() as session:
            response = session.get(url+'public-key',headers=headers,timeout=15,allow_redirects=False)
            if response.status_code != 200:
                raise ValueError('GitHub не подтвердил доступ к зашифрованному хранилищу.')
            key = response.json()
            sealed = SealedBox(PublicKey(base64.b64decode(key['key']))).encrypt(payload)
            response = session.put(url+SECRET_NAME,headers=headers,timeout=15,allow_redirects=False,
                json={'key_id':key['key_id'],'encrypted_value':base64.b64encode(sealed).decode()})
            if response.status_code not in (201,204):
                raise ValueError('GitHub не подтвердил сохранение сводки.')
    except (requests.RequestException, subprocess.SubprocessError, OSError, KeyError):
        raise ValueError('Синхронизация GitHub временно недоступна.') from None


class MonthlySync:
    def __init__(self):
        self.lock = Lock()
        self.last_digest = None
        self.next_attempt = 0

    def sync(self, points, force=False):
        if not self.lock.acquire(blocking=False):
            return 'in_progress'
        try:
            digest = hashlib.sha256(json.dumps(points,sort_keys=True).encode()).digest()
            stamp = monotonic()
            if not force and (digest == self.last_digest or stamp < self.next_attempt):
                return 'cached'
            self.next_attempt = stamp + 1800
            upload_points(points)
            self.last_digest = digest
            return 'saved'
        finally:
            self.lock.release()
