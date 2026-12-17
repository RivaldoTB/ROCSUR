"""Claim an unconfigured private n8n instance; never overwrite an existing owner."""
import json
import os
import secrets
from pathlib import Path
from urllib.request import Request, urlopen


def main():
    os.umask(0o077)
    base = 'http://localhost:5678'
    def settings():
        with urlopen(base+'/rest/settings', timeout=10) as response:
            return json.load(response)['data']['userManagement']['showSetupOnFirstLoad']
    if not settings():
        print('n8n owner already configured; no accounts or passwords changed.')
        return
    target = Path('/home/ubuntu/rocsur-private')
    if target.is_symlink():
        raise RuntimeError('Refusing symlink credentials directory')
    target.mkdir(mode=0o700, exist_ok=True); target.chmod(0o700)
    path = target/'n8n-owner.json'
    if path.exists():
        raise RuntimeError('Refusing to overwrite an existing credentials file.')
    credentials = {'email': 'admin@example.com', 'firstName': 'ROCSUR', 'lastName': 'Admin',
                   'password': 'Aa7-'+secrets.token_urlsafe(36)}
    body = json.dumps(credentials).encode()
    request = Request(base+'/rest/owner/setup', body, {'Content-Type': 'application/json', 'Origin': base})
    with urlopen(request, timeout=20) as response:
        response.read()
    with path.open('x', encoding='utf8') as file:
        json.dump(credentials, file, indent=2)
    path.chmod(0o600)
    assert not settings(), 'Owner setup was not persisted'
    print('Created technical n8n owner. Credentials remain only in /home/ubuntu/rocsur-private/n8n-owner.json (600).')


if __name__ == '__main__':
    main()
